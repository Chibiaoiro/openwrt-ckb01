include $(TOPDIR)/rules.mk

PKG_NAME:=ckb01-wifi
PKG_RELEASE:=1

include $(INCLUDE_DIR)/package.mk

define Build/Compile
endef

define Package/ckb01-wifi
  SECTION:=firmware
  CATEGORY:=Firmware
  TITLE:=CKB01 ath11k board-2.bin
  DEPENDS:=@TARGET_qualcommax
endef

define Package/ckb01-wifi/install
	$(INSTALL_DIR) $(1)/lib/firmware/ath11k/IPQ8074/hw2.0
	$(INSTALL_DATA) ./files/board-2.bin $(1)/lib/firmware/ath11k/IPQ8074/hw2.0/board-2.bin
endef

$(eval $(call BuildPackage,ckb01-wifi))
