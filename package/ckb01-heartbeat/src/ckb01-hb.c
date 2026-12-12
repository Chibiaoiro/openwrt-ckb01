// SPDX-License-Identifier: GPL-2.0
/*
 * ckb01-hb - OPPO CKB01 (SoftBank Air 5) SDX55 SysDaemon heartbeat
 *
 * The SDX55 side runs a "SysDaemon" service that talks to the host over
 * MHI IP_SW0 (exposed as "rmnet_mhi_sw0" by the stock firmware and as
 * "mhi_swip0" by mainline mhi_net) on 169.254.10.0/24, TCP port 19888.
 *
 * Two things have to happen or the modem resets the AP:
 *   1. the host sends a "HeartBeatSignal" request to 169.254.10.2:19888
 *      every few seconds and reads the 107 byte reply, and
 *   2. the host answers the modem's own requests on 169.254.10.1:19888
 *      with the same 107 byte reply.
 *
 * Protocol derived from the stock firmware and from solact's hb6.sh
 * (https://gist.github.com/solact/c680794a7b2a0e52a846a26183e348a6).
 */

#include <arpa/inet.h>
#include <errno.h>
#include <fcntl.h>
#include <net/if.h>
#include <netinet/in.h>
#include <poll.h>
#include <signal.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/socket.h>
#include <syslog.h>
#include <time.h>
#include <unistd.h>

#define IFACE		"mhi_swip0"
#define LOCAL_IP	"169.254.10.1"
#define PEER_IP		"169.254.10.2"
#define PORT		19888
#define INTERVAL	9
#define SESSION_ID	"424242"
#define CONNECT_MS	3000	/* max time to establish a connection */
#define ATTEMPT_MS	5000	/* hard cap for one whole heartbeat attempt */

/* 41 byte framing header of a request, followed by the JSON body */
static const char req_prefix[] =
	"\x80\x01\x00\x01\x00\x00\x00\x19"
	"message:MsgSendAndRecieve"
	"\x00\x00\x00\x00\x0b\x00\x01\x00\x00\x00\xa0";

static const char req_json_fmt[] =
	"{\n\t\"ApiName\" : \"HeartBeatSignal\",\n\t\"RequestBody\" : "
	"\"{\\n\\t\\\"ServProcName\\\" : \\\"service_daemon\\\",\\n\\t\\\"SessionId\\\" : %s\\n}\\n\",\n"
	"\t\"ServiceName\" : \"SysDaemon\"\n}\n";

/* exactly 107 bytes, including the trailing NUL */
static const char reply[] =
	"\x80\x01\x00\x02\x00\x00\x00\x11"
	"MsgSendAndRecieve"
	"\x00\x00\x00\x00\x0b\x00\x00\x00\x00\x00\x46"
	"{\n\t\"ErrorCode\" : 0,\n\t\"ResponseBody\" : "
	"\"{\\n\\t\\\"ErrorCode\\\" : 0\\n}\\n\"\n}\n"
	"\x00";

#define REPLY_LEN	(sizeof(reply) - 1)

static int verbose;
static int ip_ready;
static unsigned long hb_ok;

/* Release logging: syslog only, never the serial console. */
static void logmsg(const char *fmt, ...)
{
	va_list ap;

	va_start(ap, fmt);
	vsyslog(LOG_INFO, fmt, ap);
	va_end(ap);
}

static int iface_addr(const char *ifname, char *buf, size_t buflen)
{
	struct ifreq ifr;
	int fd, ret = -1;

	fd = socket(AF_INET, SOCK_DGRAM, 0);
	if (fd < 0)
		return -1;

	memset(&ifr, 0, sizeof(ifr));
	strncpy(ifr.ifr_name, ifname, IFNAMSIZ - 1);
	if (ioctl(fd, SIOCGIFADDR, &ifr) == 0) {
		struct sockaddr_in *sin = (struct sockaddr_in *)&ifr.ifr_addr;
		if (inet_ntop(AF_INET, &sin->sin_addr, buf, buflen))
			ret = 0;
	}
	close(fd);
	return ret;
}

static int iface_dstaddr(const char *ifname, char *buf, size_t buflen)
{
	struct ifreq ifr;
	int fd, ret = -1;

	fd = socket(AF_INET, SOCK_DGRAM, 0);
	if (fd < 0)
		return -1;

	memset(&ifr, 0, sizeof(ifr));
	strncpy(ifr.ifr_name, ifname, IFNAMSIZ - 1);
	if (ioctl(fd, SIOCGIFDSTADDR, &ifr) == 0) {
		struct sockaddr_in *sin = (struct sockaddr_in *)&ifr.ifr_dstaddr;
		if (inet_ntop(AF_INET, &sin->sin_addr, buf, buflen))
			ret = 0;
	}
	close(fd);
	return ret;
}

static int set_iface_addr(const char *ifname, const char *ip)
{
	struct ifreq ifr;
	struct sockaddr_in *sin;
	int fd, ret = -1;

	fd = socket(AF_INET, SOCK_DGRAM, 0);
	if (fd < 0)
		return -1;

	memset(&ifr, 0, sizeof(ifr));
	strncpy(ifr.ifr_name, ifname, IFNAMSIZ - 1);
	sin = (struct sockaddr_in *)&ifr.ifr_addr;
	sin->sin_family = AF_INET;
	inet_pton(AF_INET, ip, &sin->sin_addr);
	if (ioctl(fd, SIOCSIFADDR, &ifr) < 0)
		goto out;

	/* mhi_net is IFF_POINTOPOINT: name the far end of the link,
	 * otherwise the stack treats our own address as the peer */
	memset(&ifr, 0, sizeof(ifr));
	strncpy(ifr.ifr_name, ifname, IFNAMSIZ - 1);
	sin = (struct sockaddr_in *)&ifr.ifr_dstaddr;
	sin->sin_family = AF_INET;
	inet_pton(AF_INET, PEER_IP, &sin->sin_addr);
	if (ioctl(fd, SIOCSIFDSTADDR, &ifr) < 0)
		goto out;

	memset(&ifr, 0, sizeof(ifr));
	strncpy(ifr.ifr_name, ifname, IFNAMSIZ - 1);
	sin = (struct sockaddr_in *)&ifr.ifr_netmask;
	sin->sin_family = AF_INET;
	inet_pton(AF_INET, "255.255.255.0", &sin->sin_addr);
	if (ioctl(fd, SIOCSIFNETMASK, &ifr) < 0)
		goto out;

	memset(&ifr, 0, sizeof(ifr));
	strncpy(ifr.ifr_name, ifname, IFNAMSIZ - 1);
	if (ioctl(fd, SIOCGIFFLAGS, &ifr) < 0)
		goto out;
	ifr.ifr_flags |= IFF_UP;
	if (ioctl(fd, SIOCSIFFLAGS, &ifr) < 0)
		goto out;

	ret = 0;
out:
	close(fd);
	return ret;
}

static int ensure_ip(void)
{
	char cur[INET_ADDRSTRLEN], peer[INET_ADDRSTRLEN];

	if (iface_addr(IFACE, cur, sizeof(cur)) == 0 && !strcmp(cur, LOCAL_IP) &&
	    iface_dstaddr(IFACE, peer, sizeof(peer)) == 0 &&
	    !strcmp(peer, PEER_IP))
		return 1;

	if (set_iface_addr(IFACE, LOCAL_IP) == 0) {
		logmsg("configured %s/24 on %s (peer %s)",
		       LOCAL_IP, IFACE, PEER_IP);
		return 1;
	}

	if (!ip_ready)
		logmsg("waiting for %s (%s)", IFACE, strerror(errno));
	return 0;
}

static int open_listen(void)
{
	struct sockaddr_in addr;
	int fd, one = 1;

	fd = socket(AF_INET, SOCK_STREAM, 0);
	if (fd < 0)
		return -1;

	setsockopt(fd, SOL_SOCKET, SO_REUSEADDR, &one, sizeof(one));
	fcntl(fd, F_SETFL, fcntl(fd, F_GETFL, 0) | O_NONBLOCK);

	memset(&addr, 0, sizeof(addr));
	addr.sin_family = AF_INET;
	addr.sin_port = htons(PORT);
	inet_pton(AF_INET, LOCAL_IP, &addr.sin_addr);

	if (bind(fd, (struct sockaddr *)&addr, sizeof(addr)) < 0 ||
	    listen(fd, 8) < 0) {
		close(fd);
		return -1;
	}
	return fd;
}

static void serve_one(int lfd)
{
	struct sockaddr_in peer;
	socklen_t plen = sizeof(peer);
	char buf[512];
	int cfd;

	cfd = accept(lfd, (struct sockaddr *)&peer, &plen);
	if (cfd < 0)
		return;

	/* drain whatever the modem sent, then answer with the 107 byte reply */
	recv(cfd, buf, sizeof(buf), MSG_DONTWAIT);
	{
		size_t sent = 0;

		/* loop until the whole reply is out; a single send()
		 * may write fewer bytes than requested */
		while (sent < REPLY_LEN) {
			int n = send(cfd, reply + sent, REPLY_LEN - sent,
				     MSG_NOSIGNAL);

			if (n > 0)
				sent += n;
			else if (n < 0 && errno == EINTR)
				continue;
			else
				break;
		}
	}
	close(cfd);

	if (verbose)
		logmsg("served %s:%u", inet_ntoa(peer.sin_addr), ntohs(peer.sin_port));
}

/* serve whatever connections are already waiting, without blocking */
static void serve_pending(int lfd)
{
	struct pollfd pfd = { .fd = lfd, .events = POLLIN };
	int i;

	for (i = 0; i < 8; i++) {
		if (poll(&pfd, 1, 0) <= 0 || !(pfd.revents & POLLIN))
			break;
		serve_one(lfd);
	}
}

static int wait_fd(int fd, short events, int timeout_ms)
{
	struct pollfd pfd = { .fd = fd, .events = events };

	return poll(&pfd, 1, timeout_ms) > 0 ? 0 : -1;
}

static long msec_now(void)
{
	struct timespec ts;

	clock_gettime(CLOCK_MONOTONIC, &ts);
	return ts.tv_sec * 1000L + ts.tv_nsec / 1000000L;
}

/* wait_fd() against an absolute monotonic deadline; -1 on timeout */
static int wait_deadline(int fd, short events, long deadline)
{
	long left = deadline - msec_now();

	if (left <= 0)
		return -1;
	return wait_fd(fd, events, (int)left);
}

static void send_heartbeat(void)
{
	struct sockaddr_in addr;
	char req[512], rbuf[256];
	size_t len, sent = 0;
	long start, deadline;
	socklen_t elen;
	int fd, n, err, total = 0;

	len = sizeof(req_prefix) - 1;
	memcpy(req, req_prefix, len);
	n = snprintf(req + len, sizeof(req) - len, req_json_fmt, SESSION_ID);
	if (n <= 0 || len + n + 1 > sizeof(req))
		return;
	len += n;
	req[len++] = '\0';

	fd = socket(AF_INET, SOCK_STREAM, 0);
	if (fd < 0) {
		logmsg("heartbeat FAILED: socket: %s", strerror(errno));
		return;
	}
	fcntl(fd, F_SETFL, fcntl(fd, F_GETFL, 0) | O_NONBLOCK);

	memset(&addr, 0, sizeof(addr));
	addr.sin_family = AF_INET;
	addr.sin_port = htons(PORT);
	inet_pton(AF_INET, PEER_IP, &addr.sin_addr);

	start = msec_now();
	deadline = start + ATTEMPT_MS;

	/* non-blocking connect: a blocking one parks in SYN retransmits
	 * for ~2 minutes when the modem does not answer, and the server
	 * side starves along with it */
	if (connect(fd, (struct sockaddr *)&addr, sizeof(addr)) < 0) {
		if (errno != EINPROGRESS) {
			logmsg("heartbeat FAILED: connect: %s",
			       strerror(errno));
			goto out;
		}
		if (wait_deadline(fd, POLLOUT, start + CONNECT_MS) < 0) {
			logmsg("heartbeat FAILED: connect: timeout (%d ms)",
			       CONNECT_MS);
			goto out;
		}
		err = 0;
		elen = sizeof(err);
		if (getsockopt(fd, SOL_SOCKET, SO_ERROR, &err, &elen) < 0)
			err = errno;
		if (err != 0) {
			logmsg("heartbeat FAILED: connect: %s", strerror(err));
			goto out;
		}
	}

	while (sent < len) {
		n = send(fd, req + sent, len - sent, MSG_NOSIGNAL);
		if (n > 0) {
			sent += n;
			continue;
		}
		if (n < 0 && errno == EINTR)
			continue;
		if (n < 0 && (errno == EAGAIN || errno == EWOULDBLOCK)) {
			if (wait_deadline(fd, POLLOUT, deadline) == 0)
				continue;
			logmsg("heartbeat FAILED: write: timeout");
			goto out;
		}
		logmsg("heartbeat FAILED: write: %s", strerror(errno));
		goto out;
	}

	/* read the reply, but stop as soon as it is complete: the modem
	 * may hold the connection open, so never wait for it to close */
	while (total < (int)REPLY_LEN) {
		if (wait_deadline(fd, POLLIN, deadline) < 0) {
			logmsg("heartbeat FAILED: timeout (reply=%d bytes)",
			       total);
			goto out;
		}
		n = recv(fd, rbuf, REPLY_LEN - total, 0);
		if (n > 0)
			total += n;
		else if (n < 0 && (errno == EINTR || errno == EAGAIN ||
				   errno == EWOULDBLOCK))
			continue;
		else if (n < 0) {
			logmsg("heartbeat FAILED: read: %s", strerror(errno));
			goto out;
		} else
			break;	/* peer closed */
	}

	if (total == (int)REPLY_LEN)
		logmsg("heartbeat ok (%lu)", ++hb_ok);
	else
		logmsg("heartbeat FAILED: reply=%d bytes (expected %zu)",
		       total, REPLY_LEN);
out:
	close(fd);
}

static void dump(const char *what, const char *buf, size_t len)
{
	fwrite(buf, 1, len, stdout);
	fflush(stdout);
	fprintf(stderr, "%s: %zu bytes\n", what, len);
}

int main(int argc, char **argv)
{
	struct sigaction sa;
	long next_ms = 0;
	int lfd = -1;

	if (argc > 1 && !strcmp(argv[1], "--dump-reply")) {
		dump("reply", reply, REPLY_LEN);
		return 0;
	}
	if (argc > 1 && !strcmp(argv[1], "--dump-req")) {
		char req[512];
		size_t len = sizeof(req_prefix) - 1;
		int n;

		memcpy(req, req_prefix, len);
		n = snprintf(req + len, sizeof(req) - len, req_json_fmt, SESSION_ID);
		if (n < 0 || len + (size_t)n + 1 > sizeof(req)) {
			fprintf(stderr, "--dump-req: request does not fit buffer\n");
			return 1;
		}
		len += n + 1;
		req[len - 1] = '\0';
		dump("req", req, len);
		return 0;
	}
	if (argc > 1 && (!strcmp(argv[1], "-v") || !strcmp(argv[1], "--verbose")))
		verbose = 1;

	memset(&sa, 0, sizeof(sa));
	sa.sa_handler = SIG_IGN;
	sigaction(SIGPIPE, &sa, NULL);

	openlog("ckb01-hb", LOG_PID, LOG_DAEMON);

	logmsg("starting: %s %s/24 <-> %s:%d, every %ds",
	       IFACE, LOCAL_IP, PEER_IP, PORT, INTERVAL);

	for (;;) {
		struct pollfd pfd;
		int timeout = 1000;

		if (ensure_ip()) {
			if (lfd < 0) {
				lfd = open_listen();
				if (lfd >= 0)
					logmsg("listening on %s:%d", LOCAL_IP, PORT);
			}
			ip_ready = 1;
		} else {
			ip_ready = 0;
		}

		/* Schedule on the monotonic clock, not wall time: this
		 * box boots at 1970 and NTP steps the clock later;
		 * a wall-clock deadline could be stretched (or skipped)
		 * by such a step, and the modem's ~35 s watchdog would
		 * not care why the heartbeat was late. */
		if (msec_now() >= next_ms) {
			if (lfd >= 0) {
				/* serve before and after the attempt, so a
				 * slow client exchange can never starve the
				 * server direction */
				serve_pending(lfd);
				send_heartbeat();
				serve_pending(lfd);
			}
			next_ms = msec_now() + INTERVAL * 1000L;
		}

		if (lfd < 0) {
			sleep(2);
			continue;
		}

		pfd.fd = lfd;
		pfd.events = POLLIN;
		if (poll(&pfd, 1, timeout) > 0 && (pfd.revents & POLLIN))
			serve_one(lfd);
	}

	return 0;
}
