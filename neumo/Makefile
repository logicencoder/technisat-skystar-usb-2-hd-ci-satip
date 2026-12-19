# SkyStar USB 2 HD CI (az6027 + patched stb0899 + stb6100) for neumo-drivers.
# neumo-drivers replace dvb_core with their own (spectrum, I/Q, blind scan for the TBS 5590), so the
# stock az6027/dvb_usb no longer load (6 symbol CRCs differ). This builds az6027.c from Linux v7.0 on
# neumo's dvb-usb framework and our stb0899 (../stb0899-module, -DSKYSTAR_NEUMO) on neumo's headers;
# stb6100 comes from neumo-drivers. See README.md here.
KVERSION ?= $(shell uname -r)
KDIR := /lib/modules/$(KVERSION)/build
NEUMO ?= $(HOME)/sat-viewer/neumo-drivers
N := $(NEUMO)/neumo
PWD := $(shell pwd)

obj-m += stb0899.o dvb-usb-az6027.o
stb0899-objs := stb0899_drv.o stb0899_algo.o
dvb-usb-az6027-objs := az6027.o

FLAGS := --include=$(N)/include/kernel_compat.h --include=$(PWD)/neumo-names.h -DCONFIG_DVB_MMAP -DSKYSTAR_NEUMO \
	-I$(N)/include -I$(N)/include/linux -I$(N)/dvb-core -I$(N)/dvb-usb -I$(N)/frontends -I$(N)/tuners \
	-I$(PWD)/../stb0899-module

all: sources
	$(MAKE) -C $(KDIR) M=$(PWD) NOSTDINC_FLAGS="$(FLAGS)" KBUILD_EXTRA_SYMBOLS=$(NEUMO)/Module.symvers modules

# The stb0899 sources stay in ../stb0899-module (one copy); Kbuild needs them here.
sources:
	for f in stb0899_drv.c stb0899_algo.c; do ln -sf ../stb0899-module/$$f $$f; done

install: all
	sudo install -d /lib/modules/$(KVERSION)/updates/skystar
	sudo install -m 0644 stb0899.ko dvb-usb-az6027.ko /lib/modules/$(KVERSION)/updates/skystar/
	sudo depmod -a $(KVERSION)

clean:
	$(MAKE) -C $(KDIR) M=$(PWD) clean
	rm -f stb0899_drv.c stb0899_algo.c
