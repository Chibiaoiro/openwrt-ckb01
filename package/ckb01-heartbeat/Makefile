include $(TOPDIR)/rules.mk

PKG_NAME:=ckb01-heartbeat
PKG_RELEASE:=4

include $(INCLUDE_DIR)/package.mk

define Package/ckb01-heartbeat
  SECTION:=utils
  CATEGORY:=Utilities
  TITLE:=OPPO CKB01 SDX55 SysDaemon heartbeat
  DEPENDS:=@TARGET_qualcommax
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

define Package/ckb01-heartbeat/install
	$(INSTALL_DIR) $(1)/usr/sbin $(1)/etc/init.d
	$(INSTALL_BIN) $(PKG_BUILD_DIR)/ckb01-hb $(1)/usr/sbin/ckb01-hb
	$(INSTALL_BIN) ./files/ckb01-hb.init $(1)/etc/init.d/ckb01-hb
endef

$(eval $(call BuildPackage,ckb01-heartbeat))
