/* SPDX-License-Identifier: GPL-2.0 */
/*
 * Stock dvb-core type names -> neumo-drivers names, for the SkyStar sources built by ./Makefile.
 * neumo-drivers (deeptho, TBS 5590 spectrum / I/Q / blind scan) prefix every dvb-core and dvb-usb
 * type with neumo_ because their structs differ from the kernel's. az6027.c (Linux v7.0) and our
 * stb0899 (../stb0899-module) keep the stock names, so one source serves both builds.
 * Force-included by ./Makefile only (-include), never by the stock build in ../stb0899-module.
 */
#pragma once
#define dvb_frontend			neumo_dvb_frontend
#define dvb_frontend_ops		neumo_dvb_frontend_ops
#define dvb_frontend_internal_info	neumo_dvb_frontend_internal_info
#define dvb_frontend_tune_settings	neumo_dvb_frontend_tune_settings
#define dtv_frontend_properties		neumo_dtv_frontend_properties
#define dvb_tuner_ops			neumo_dvb_tuner_ops
#define dvbfe_algo			neumo_dvbfe_algo
#define dvbfe_search			neumo_dvbfe_search
#define dvb_usb_device			neumo_dvb_usb_device
#define dvb_usb_device_properties	neumo_dvb_usb_device_properties
#define dvb_usb_device_description	neumo_dvb_usb_device_description
#define dvb_usb_adapter			neumo_dvb_usb_adapter
#define dvb_usb_adapter_properties	neumo_dvb_usb_adapter_properties
#define dvb_usb_adapter_fe_properties	neumo_dvb_usb_adapter_fe_properties
#define dvb_usb_fe_adapter		neumo_dvb_usb_fe_adapter
#define dvb_rc_legacy			neumo_dvb_rc_legacy
#define dvb_rc				neumo_dvb_rc
#define dvb_ca_en50221			neumo_dvb_ca_en50221
#define dvb_ca_en50221_init		neumo_dvb_ca_en50221_init
#define dvb_ca_en50221_release		neumo_dvb_ca_en50221_release
#define dvb_ca_en50221_camready_irq	neumo_dvb_ca_en50221_camready_irq
#define dvb_ca_en50221_camchange_irq	neumo_dvb_ca_en50221_camchange_irq
#define dvb_ca_en50221_frda_irq		neumo_dvb_ca_en50221_frda_irq
