#!/usr/bin/env python3
"""Checks of tbs5590.c without the card: its register functions run in user space against a fake USB.
Usage: tbs5590_test.py PATH/tbs5590.c   (build folder: a private temporary one)"""
import re, subprocess, sys, tempfile, pathlib
src = pathlib.Path(sys.argv[1]).read_text()
part = src[src.index("static int tbs5590_op_rw("):src.index("static void tbs5590_RF_ctrl(")]
defs = "\n".join(l for l in src.splitlines() if re.match(r"#define (TBS5590_(READ|WRITE)_MSG|ecp3_)", l))
C = r'''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>
typedef unsigned char u8; typedef unsigned short u16; typedef unsigned int u32;
#define GFP_KERNEL 0
#define USB_DIR_IN 0x80
#define USB_DIR_OUT 0
#define USB_TYPE_VENDOR 0x40
#define usb_rcvctrlpipe(d,e) 1
#define usb_sndctrlpipe(d,e) 0
#define I2C_FUNC_I2C 1
#define err(...) do{}while(0)
#define pr_err(...) do{}while(0)
#define pr_err_ratelimited(...) do{}while(0)
#define dev_err(...) do{}while(0)
#define dev_err_ratelimited(...) do{}while(0)
struct mutex{int held;}; struct usb_device{int dev;};
struct neumo_dvb_usb_device{struct usb_device*udev; struct mutex i2c_mutex; struct i2c_adapter*pad;};
struct i2c_adapter{void*data;}; struct i2c_msg{u16 addr,flags,len;u8*buf;};
struct i2c_algorithm{int(*master_xfer)(struct i2c_adapter*,struct i2c_msg*,int);u32(*functionality)(struct i2c_adapter*);};
#define i2c_get_adapdata(a) ((a)->data)
static struct mutex*the_mutex; static int unlocked,writes_lnb,fail_reads,calls; static u8 last[16],reg[8];
static void mutex_lock(struct mutex*m){if(m->held)abort();m->held=1;}
static int mutex_lock_interruptible(struct mutex*m){mutex_lock(m);return 0;}
static void mutex_unlock(struct mutex*m){m->held=0;}
static void*kmalloc(size_t n,int f){void*p=malloc(n);memset(p,0xAA,n);return p;}
static void*kzalloc(size_t n,int f){return calloc(1,n);}
#define kfree free
static int usb_control_msg(struct usb_device*d,int pipe,int rq,int t,int v,int i,void*b,int n,int to){
 calls++; if(!the_mutex->held)unlocked++;
 if(t&USB_DIR_IN){ if(fail_reads)return -110; memcpy(b,reg,n<8?n:8); return n; }
 u8*p=b; if(p[2]==0x8&&rq==0x80){writes_lnb++;memcpy(last,p+3,8);memcpy(reg,p+3,8);} return n;}
enum fe_sec_voltage{SEC_VOLTAGE_13,SEC_VOLTAGE_18,SEC_VOLTAGE_OFF};
struct neumo_dvb_usb_device_x; struct dvba{void*priv;}; struct neumo_dvb_frontend{struct dvba*dvb;};
struct dev2{struct i2c_adapter i2c_adap;};
'''
C += r'''
struct devall{struct usb_device*udev;struct mutex i2c_mutex;struct i2c_adapter i2c_adap;};
#define neumo_dvb_usb_device devall
struct neumo_dvb_usb_adapter{struct devall*dev;};
''' + defs + "\n" + part + r'''
static int bad; static void ok(int c,const char*w){printf("%s %s\n",c?"ok  ":"FAIL",w);if(!c)bad=1;}
int main(void){struct usb_device u;struct devall d={.udev=&u};d.i2c_adap.data=&d;the_mutex=&d.i2c_mutex;
 struct neumo_dvb_usb_adapter a={&d};struct dvba da={&a};struct neumo_dvb_frontend fe={&da};
 u8 start[8]={1,0,1,0,7,7,7,7};memcpy(reg,start,8);
 int r=tbs5590_set_voltage(&fe,SEC_VOLTAGE_18);
 ok(r==0&&last[1]==1&&last[2]==0&&last[0]==1&&last[7]==7,"18 V: only its two bits change");
 r=tbs5590_set_voltage(&fe,SEC_VOLTAGE_13);ok(r==0&&last[1]==0&&last[2]==0,"13 V");
 r=tbs5590_set_voltage(&fe,SEC_VOLTAGE_OFF);ok(r==0&&last[2]==1,"off");
 ok(unlocked==0,"every USB message of a register change is under the i2c lock");
 fail_reads=1;writes_lnb=0;r=tbs5590_set_voltage(&fe,SEC_VOLTAGE_18);
 ok(r<0,"a failed read is reported");ok(writes_lnb==0,"after a failed read nothing is written");
 ok(!d.i2c_mutex.held,"the lock is free again");
 u8 b[2]={9,9};tbs5590_op_rw(&u,0x91,0,0,b,2,TBS5590_READ_MSG);ok(b[0]==0&&b[1]==0,"a failed read gives zeros, not memory");
 return bad;}
'''
C = C.replace("struct neumo_dvb_usb_device{struct usb_device*udev; struct mutex i2c_mutex; struct i2c_adapter*pad;};", "")
bad = 0
with tempfile.TemporaryDirectory() as t:
    (pathlib.Path(t)/"t.c").write_text(C)
    subprocess.run(["gcc", "-w", "-O0", "-o", t+"/t", t+"/t.c"], check=True)
    r = subprocess.run([t+"/t"], text=True, capture_output=True); print(r.stdout, end=""); bad |= r.returncode != 0
    subprocess.run(["gcc", "-w", "-O0", "-fsanitize=address", "-o", t+"/a", t+"/t.c"], check=True)
    r = subprocess.run([t+"/a"], text=True, capture_output=True); over = "AddressSanitizer" in r.stderr; bad |= over
    print("FAIL" if over else "ok  ", "no byte outside its own buffer is read")
# The si2183 reference: fe and fe2 both carry si2183_release, each detach gives one back.
s = src[src.index("if(hardware_ver == 0x5301)"):src.index("else if(hardware_ver==0x5590)")]
got = len(re.findall(r"(?:try_|__)module_get\(client_demod->", s))
print("ok  " if got == 2 else "FAIL", f"si2183 is taken twice, once for each frontend: {got}")
sys.exit(bool(bad or got != 2))
