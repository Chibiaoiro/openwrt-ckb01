#
# Copyright (C) 2015-2016 OpenWrt.org
#
# This is free software, licensed under the GNU General Public License v3.
#

include $(TOPDIR)/rules.mk

PKG_NAME:=CKB01_IPQ8074
PKG_VERSION:=1
PKG_RELEASE:=2

include $(INCLUDE_DIR)/package.mk

define Package/CKB01_IPQ8074
  TITLE:=OPPO CKB01 IPQ8074
endef

define Build/Prepare
endef

define Build/Configure
endef

define Build/Compile
endef

define Package/CKB01_IPQ8074/install
	$(INSTALL_DIR) $(1)/lib/firmware/IPQ8074/WIFI_FW/
	$(INSTALL_BIN) ./files/bdwlan.b210 $(1)/lib/firmware/IPQ8074/WIFI_FW/
	$(INSTALL_BIN) ./files/bdwlan.b293 $(1)/lib/firmware/IPQ8074/WIFI_FW/
	$(INSTALL_BIN) ./files/m3_fw.b02 $(1)/lib/firmware/IPQ8074/WIFI_FW/
	$(INSTALL_BIN) ./files/bdwlan.b211 $(1)/lib/firmware/IPQ8074/WIFI_FW/
	$(INSTALL_BIN) ./files/bdwlan.b90 $(1)/lib/firmware/IPQ8074/WIFI_FW/
	$(INSTALL_BIN) ./files/m3_fw.flist $(1)/lib/firmware/IPQ8074/WIFI_FW/
	$(INSTALL_BIN) ./files/bdwlan.b212 $(1)/lib/firmware/IPQ8074/WIFI_FW/
	$(INSTALL_BIN) ./files/bdwlan.bin $(1)/lib/firmware/IPQ8074/WIFI_FW/
	$(INSTALL_BIN) ./files/m3_fw.mdt $(1)/lib/firmware/IPQ8074/WIFI_FW/
	$(INSTALL_BIN) ./files/bdwlan.b213 $(1)/lib/firmware/IPQ8074/WIFI_FW/
	$(INSTALL_BIN) ./files/bdwlan_ctl.b260 $(1)/lib/firmware/IPQ8074/WIFI_FW/
	$(INSTALL_BIN) ./files/q6_fw.b00 $(1)/lib/firmware/IPQ8074/WIFI_FW/
	$(INSTALL_BIN) ./files/bdwlan.b214 $(1)/lib/firmware/IPQ8074/WIFI_FW/
	$(INSTALL_BIN) ./files/bdwlan_ctl.b290 $(1)/lib/firmware/IPQ8074/WIFI_FW/
	$(INSTALL_BIN) ./files/q6_fw.b01 $(1)/lib/firmware/IPQ8074/WIFI_FW/
	$(INSTALL_BIN) ./files/bdwlan.b215 $(1)/lib/firmware/IPQ8074/WIFI_FW/
	$(INSTALL_BIN) ./files/bdwlan_ctl.b291 $(1)/lib/firmware/IPQ8074/WIFI_FW/
	$(INSTALL_BIN) ./files/q6_fw.b02 $(1)/lib/firmware/IPQ8074/WIFI_FW/
	$(INSTALL_BIN) ./files/bdwlan.b230 $(1)/lib/firmware/IPQ8074/WIFI_FW/
	$(INSTALL_BIN) ./files/bdwlan_ctl.b292 $(1)/lib/firmware/IPQ8074/WIFI_FW/
	$(INSTALL_BIN) ./files/q6_fw.b03 $(1)/lib/firmware/IPQ8074/WIFI_FW/
	$(INSTALL_BIN) ./files/bdwlan.b231 $(1)/lib/firmware/IPQ8074/WIFI_FW/
	$(INSTALL_BIN) ./files/bdwlan_ctl.b293 $(1)/lib/firmware/IPQ8074/WIFI_FW/
	$(INSTALL_BIN) ./files/q6_fw.b04 $(1)/lib/firmware/IPQ8074/WIFI_FW/
	$(INSTALL_BIN) ./files/bdwlan.b240 $(1)/lib/firmware/IPQ8074/WIFI_FW/
	$(INSTALL_BIN) ./files/bdwlan_filterless.b215 $(1)/lib/firmware/IPQ8074/WIFI_FW/
	$(INSTALL_BIN) ./files/q6_fw.b05 $(1)/lib/firmware/IPQ8074/WIFI_FW/
	$(INSTALL_BIN) ./files/bdwlan.b260 $(1)/lib/firmware/IPQ8074/WIFI_FW/
	$(INSTALL_BIN) ./files/firmware_rdp_feature.ini $(1)/lib/firmware/IPQ8074/WIFI_FW/
	$(INSTALL_BIN) ./files/q6_fw.b07 $(1)/lib/firmware/IPQ8074/WIFI_FW/
	$(INSTALL_BIN) ./files/bdwlan.b290 $(1)/lib/firmware/IPQ8074/WIFI_FW/
	$(INSTALL_BIN) ./files/fw_version.txt $(1)/lib/firmware/IPQ8074/WIFI_FW/
	$(INSTALL_BIN) ./files/q6_fw.b08 $(1)/lib/firmware/IPQ8074/WIFI_FW/
	$(INSTALL_BIN) ./files/bdwlan.b291 $(1)/lib/firmware/IPQ8074/WIFI_FW/
	$(INSTALL_BIN) ./files/m3_fw.b00 $(1)/lib/firmware/IPQ8074/WIFI_FW/
	$(INSTALL_BIN) ./files/q6_fw.flist $(1)/lib/firmware/IPQ8074/WIFI_FW/
	$(INSTALL_BIN) ./files/bdwlan.b292 $(1)/lib/firmware/IPQ8074/WIFI_FW/
	$(INSTALL_BIN) ./files/m3_fw.b01 $(1)/lib/firmware/IPQ8074/WIFI_FW/
	$(INSTALL_BIN) ./files/q6_fw.mdt $(1)/lib/firmware/IPQ8074/WIFI_FW/
endef

$(eval $(call BuildPackage,CKB01_IPQ8074))
