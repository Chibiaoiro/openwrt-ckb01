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
 * All socket operations are non-blocking with short timeouts: the modem is
 * not always listening, and a blocking connect() would wedge the daemon
 * (and stop us from answering the modem) for minutes.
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
#include <time.h>
#include <unistd.h>

#define IFACE		"mhi_swip0"
#define LOCAL_IP	"169.254.10.1"
#define PEER_IP		"169.254.10.2"
#define PORT		19888
#define INTERVAL	9
#define TIMEOUT_MS	2000
#define SESSION_ID	"424242"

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
static unsigned long ok_count;
static const char *log_path;
static FILE *log_fp;

static void logmsg(const char *fmt, ...)
{
	va_list ap, ap2;
	time_t now = time(NULL);
	struct tm tm;
	char buf[512];

	localtime_r(&now, &tm);
	va_start(ap, fmt);
	vsnprintf(buf, sizeof(buf), fmt, ap);
	va_end(ap);

	printf("%02d:%02d:%02d %s\n", tm.tm_hour, tm.tm_min, tm.tm_sec, buf);
	fflush(stdout);

	if (log_fp) {
		fprintf(log_fp, "%02d:%02d:%02d %s\n", tm.tm_hour, tm.tm_min, tm.tm_sec, buf);
		fflush(log_fp);
	}
	(void)ap2;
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

static int set_iface_addr(const char *ifname, const char *ip, const char *peer)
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

	memset(&ifr, 0, sizeof(ifr));
	strncpy(ifr.ifr_name, ifname, IFNAMSIZ - 1);
	sin = (struct sockaddr_in *)&ifr.ifr_netmask;
	sin->sin_family = AF_INET;
	inet_pton(AF_INET, "255.255.255.0", &sin->sin_addr);
	if (ioctl(fd, SIOCSIFNETMASK, &ifr) < 0)
		goto out;

	/* mhi_net makes a point-to-point netdev; point it at the modem */
	memset(&ifr, 0, sizeof(ifr));
	strncpy(ifr.ifr_name, ifname, IFNAMSIZ - 1);
	sin = (struct sockaddr_in *)&ifr.ifr_dstaddr;
	sin->sin_family = AF_INET;
	inet_pton(AF_INET, peer, &sin->sin_addr);
	ioctl(fd, SIOCSIFDSTADDR, &ifr);	/* best effort */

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
	char cur[INET_ADDRSTRLEN];

	if (iface_addr(IFACE, cur, sizeof(cur)) == 0 && !strcmp(cur, LOCAL_IP))
		return 1;

	if (set_iface_addr(IFACE, LOCAL_IP, PEER_IP) == 0) {
		logmsg("configured %s/24 on %s (peer %s)", LOCAL_IP, IFACE, PEER_IP);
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

	recv(cfd, buf, sizeof(buf), MSG_DONTWAIT);
	send(cfd, reply, REPLY_LEN, MSG_NOSIGNAL);
	close(cfd);

	if (verbose)
		logmsg("served %s:%u", inet_ntoa(peer.sin_addr), ntohs(peer.sin_port));
}

static void send_heartbeat(void)
{
	struct sockaddr_in addr;
	struct pollfd pfd;
	char req[512];
	size_t len;
	int fd, n, err = 0;
	socklen_t elen = sizeof(err);
	int total = 0;

	len = sizeof(req_prefix) - 1;
	memcpy(req, req_prefix, len);
	n = snprintf(req + len, sizeof(req) - len, req_json_fmt, SESSION_ID);
	if (n <= 0 || len + n + 1 > sizeof(req))
		return;
	len += n;
	req[len++] = '\0';

	fd = socket(AF_INET, SOCK_STREAM, 0);
	if (fd < 0)
		return;
	fcntl(fd, F_SETFL, fcntl(fd, F_GETFL, 0) | O_NONBLOCK);

	memset(&addr, 0, sizeof(addr));
	addr.sin_family = AF_INET;
	addr.sin_port = htons(PORT);
	inet_pton(AF_INET, PEER_IP, &addr.sin_addr);

	if (connect(fd, (struct sockaddr *)&addr, sizeof(addr)) < 0 &&
	    errno != EINPROGRESS) {
		logmsg("send failed: connect: %s", strerror(errno));
		close(fd);
		return;
	}

	pfd.fd = fd;
	pfd.events = POLLOUT;
	if (poll(&pfd, 1, TIMEOUT_MS) <= 0) {
		logmsg("send failed: connect timeout (%d ms)", TIMEOUT_MS);
		close(fd);
		return;
	}

	if (getsockopt(fd, SOL_SOCKET, SO_ERROR, &err, &elen) < 0 || err) {
		logmsg("send failed: connect: %s", strerror(err));
		close(fd);
		return;
	}

	pfd.events = POLLOUT;
	if (poll(&pfd, 1, TIMEOUT_MS) <= 0 ||
	    send(fd, req, len, MSG_NOSIGNAL) < 0) {
		logmsg("send failed: write: %s", strerror(errno));
		close(fd);
		return;
	}

	while (total < 4096) {
		pfd.events = POLLIN;
		if (poll(&pfd, 1, TIMEOUT_MS) <= 0)
			break;
		n = recv(fd, req, sizeof(req), 0);
		if (n <= 0)
			break;
		total += n;
	}
	close(fd);

	if (total == (int)REPLY_LEN) {
		ok_count++;
		if (verbose || ok_count % 20 == 1)
			logmsg("heartbeat ok (%lu)", ok_count);
	} else {
		logmsg("heartbeat FAILED: reply=%d bytes (expected %zu)",
		       total, REPLY_LEN);
	}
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
	time_t next = 0;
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
		len += n + 1;
		req[len - 1] = '\0';
		dump("req", req, len);
		return 0;
	}
	if (argc > 1 && (!strcmp(argv[1], "-v") || !strcmp(argv[1], "--verbose")))
		verbose = 1;

	log_path = getenv("CKB01_HB_LOG");
	if (log_path)
		log_fp = fopen(log_path, "a");

	memset(&sa, 0, sizeof(sa));
	sa.sa_handler = SIG_IGN;
	sigaction(SIGPIPE, &sa, NULL);

	logmsg("starting: %s %s/24 <-> %s:%d, every %ds",
	       IFACE, LOCAL_IP, PEER_IP, PORT, INTERVAL);

	for (;;) {
		struct pollfd pfd;
		time_t now;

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

		now = time(NULL);
		if (now >= next) {
			if (lfd >= 0)
				send_heartbeat();
			next = now + INTERVAL;
		}

		if (lfd < 0) {
			sleep(2);
			continue;
		}

		pfd.fd = lfd;
		pfd.events = POLLIN;
		if (poll(&pfd, 1, 1000) > 0 && (pfd.revents & POLLIN))
			serve_one(lfd);
	}

	return 0;
}
