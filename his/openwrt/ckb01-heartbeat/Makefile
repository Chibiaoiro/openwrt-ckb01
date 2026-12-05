include $(TOPDIR)/rules.mk

PKG_NAME:=ckb01-heartbeat
PKG_RELEASE:=13

include $(INCLUDE_DIR)/package.mk

define Package/ckb01-heartbeat
  SECTION:=utils
  CATEGORY:=Utilities
  TITLE:=OPPO CKB01 SDX55 SysDaemon heartbeat
  DEPENDS:=@TARGET_qualcommax +ethtool
endef

define Package/ckb01-heartbeat/description
 Emulates the stock firmware's SysDaemon heartbeat on MHI IP_SW0 so that
 the SDX55 modem does not reset the AP after a few seconds.
endef

define Build/Prepare
	mkdir -p $(PKG_BUILD_DIR)
	$(CP) ./src/* $(PKG_BUILD_DIR)/
endef

define Build/Compile
	$(TARGET_CC) $(TARGET_CFLAGS) $(TARGET_LDFLAGS) \
		-o $(PKG_BUILD_DIR)/ckb01-hb $(PKG_BUILD_DIR)/ckb01-hb.c
endef

define Package/ckb01-heartbeat/conffiles
/etc/ckb01-uplink.conf
endef

define Package/ckb01-heartbeat/install
	$(INSTALL_DIR) $(1)/usr/sbin $(1)/etc/init.d $(1)/etc/uci-defaults
	$(INSTALL_BIN) $(PKG_BUILD_DIR)/ckb01-hb $(1)/usr/sbin/ckb01-hb
	$(INSTALL_BIN) ./files/ckb01-hb.init $(1)/etc/init.d/ckb01-hb
	$(INSTALL_BIN) ./files/ckb01-wdt-off $(1)/etc/init.d/ckb01-wdt-off
	$(INSTALL_BIN) ./files/ckb01-log $(1)/etc/init.d/ckb01-log
	$(INSTALL_BIN) ./files/ckb01-pm $(1)/etc/init.d/ckb01-pm
	$(INSTALL_BIN) ./files/ckb01-pcie-link.init $(1)/etc/init.d/ckb01-pcie-link
	$(INSTALL_BIN) ./files/ckb01-pcie-link $(1)/usr/sbin/ckb01-pcie-link
	$(INSTALL_BIN) ./files/ckb01-wifi $(1)/etc/init.d/ckb01-wifi
	$(INSTALL_BIN) ./files/90-ckb01-firewall $(1)/etc/uci-defaults/90-ckb01-firewall
	$(INSTALL_BIN) ./files/91-ckb01-lan $(1)/etc/uci-defaults/91-ckb01-lan
	$(INSTALL_DIR) $(1)/etc/hotplug.d/iface
	$(INSTALL_BIN) ./files/99-ckb01-tunnel.hotplug $(1)/etc/hotplug.d/iface/99-ckb01-tunnel
	$(INSTALL_BIN) ./files/ckb01-uplink-apply $(1)/usr/sbin/ckb01-uplink-apply
	$(INSTALL_BIN) ./files/ckb01-tunnel-up $(1)/usr/sbin/ckb01-tunnel-up
	$(INSTALL_BIN) ./files/ckb01-split-setup $(1)/usr/sbin/ckb01-split-setup
	$(INSTALL_BIN) ./files/97-ckb01-pppoe-defroute $(1)/etc/hotplug.d/iface/97-ckb01-pppoe-defroute
	$(INSTALL_BIN) ./files/ckb01-tunnel.init $(1)/etc/init.d/ckb01-tunnel
	$(INSTALL_DATA) ./files/ckb01-uplink.conf $(1)/etc/ckb01-uplink.conf
	$(INSTALL_DIR) $(1)/etc/dropbear
	$(INSTALL_DATA) ./files/authorized_keys $(1)/etc/dropbear/authorized_keys
	chmod 0600 $(1)/etc/dropbear/authorized_keys
	$(INSTALL_DIR) $(1)/usr/sbin
	$(INSTALL_BIN) ./files/ckb01-usbroot $(1)/usr/sbin/ckb01-usbroot
	$(INSTALL_DIR) $(1)/etc/hotplug.d/iface
	$(INSTALL_BIN) ./files/98-ckb01-pppoe-dns $(1)/etc/hotplug.d/iface/98-ckb01-pppoe-dns
endef

$(eval $(call BuildPackage,ckb01-heartbeat))
