include $(TOPDIR)/rules.mk

PKG_NAME:=ckb01-vendord
PKG_RELEASE:=2

include $(INCLUDE_DIR)/package.mk

define Package/ckb01-vendord
  SECTION:=utils
  CATEGORY:=Utilities
  TITLE:=CKB01 vendor SysDaemon (service_daemon)
  DEPENDS:=@TARGET_qualcommax
endef

define Build/Compile
endef

define Package/ckb01-vendord/install
	$(INSTALL_DIR) $(1)/usr/bin $(1)/usr/lib
	$(INSTALL_BIN) ./files/bin/service_daemon $(1)/usr/bin/service_daemon
	$(INSTALL_BIN) ./files/bin/oatprsync $(1)/usr/bin/oatprsync
	$(INSTALL_DIR) $(1)/usr/lib
	$(CP) ./files/lib/*.so* $(1)/usr/lib/
	$(LN) libjsoncpp.so.1.9.0 $(1)/usr/lib/libjsoncpp.so.21
	$(INSTALL_DIR) $(1)/etc/sysdaemon/reglist $(1)/etc/sysdaemon/script
	$(CP) ./files/etc/sysdaemon/reglist/*.json $(1)/etc/sysdaemon/reglist/
	$(CP) ./files/etc/sysdaemon/script/*.sh $(1)/etc/sysdaemon/script/
	$(INSTALL_DIR) $(1)/etc/configure
	$(INSTALL_DATA) ./files/etc/configure/service_daemon.json $(1)/etc/configure/service_daemon.json
	$(INSTALL_DIR) $(1)/etc/init.d
	$(INSTALL_BIN) ./files/ckb01-vendord.init $(1)/etc/init.d/ckb01-vendord
endef

$(eval $(call BuildPackage,ckb01-vendord))
