# Building and booting Linux 2.0.36 with a modern toolchain

This guide covers building the patched Linux 2.0.36 source tree on modern x86-64 Arch Linux, booting a minimal userspace that prints a message, and booting an installed Red Hat Linux 5.2 root filesystem in QEMU.

[![Linux 2.0.36 Boot Demo](https://img.youtube.com/vi/tOvug--WhGA/0.jpg)](https://youtu.be/tOvug--WhGA)

*Click the image above to watch the boot demonstration on YouTube.*

The clean-checkout build was tested with GCC 16.2.1 and GNU binutils 2.47. The target is 32-bit x86, not x86-64. The compatibility patches and compiler/linker wrappers are already included in the patched repository. These instructions do not apply directly to an unmodified 1998 kernel tarball.

## 1. Install host dependencies

On Arch Linux:

```bash
sudo pacman -S --needed base-devel git bc python perl qemu-system-x86 qemu-img e2fsprogs
```

The kernel's 16-bit boot code also requires `as86` and `ld86` from `bin86`, available through the AUR. Install `bin86` using your preferred AUR workflow. For example, with an existing `yay` installation:

```bash
yay -S bin86
```

Verify that the required tools are available:

```bash
command -v gcc ld as as86 ld86 make qemu-system-i386 mke2fs
gcc --version
ld --version
```

No 32-bit libc is required for the kernel or the assembly-only init below. Host-side utilities are compiled for the host architecture.

## 2. Clone and build

For a local clone, starting in the parent directory of an existing patched checkout named `linux`:

```bash
git clone ./linux linux-2.0.36-modern
cd linux-2.0.36-modern
```

For a remote clone, replace `./linux` with the repository URL. The public repository URL was not available when this guide was written.

Use the supplied Red Hat 5.2 i386 configuration:

```bash
cp configs/redhat52-i386.config .config
make ARCH=i386 oldconfig
make ARCH=i386 dep
./build-compat.sh build.log
```

Unlike current Linux kernels, this version requires a separate `make dep` step after configuration. `build-compat.sh` uses the supplied `gcc-compat` and `ld-compat` setup, 32-bit assembly, and the `bzImage` target.

Check the results:

```bash
ls -lh vmlinux arch/i386/boot/bzImage
file vmlinux arch/i386/boot/bzImage
```

Expected output includes a statically linked ELF 32-bit i386 `vmlinux` and a Linux 2.0.36 `bzImage` using boot protocol 2.01. In the tested build, the files were approximately 1.1 MiB and 504 KiB respectively.

`vmlinux` contains the uncompressed kernel and symbols useful for GDB. `bzImage` contains the boot sector, setup code, and compressed kernel.

## 3. Create a bootable floppy image

Use the kernel's original floppy boot code rather than QEMU's direct `-kernel` loader. The latter was observed to overwrite part of the setup code when loading this old boot protocol.

The root device is stored in two bytes at offset 508 (`0x1fc`) of the boot sector, minor number first and major number second.

| Root filesystem device | Major | Minor | Bytes at offset 508 |
| --- | ---: | ---: | --- |
| `/dev/hda` (filesystem on entire IDE disk) | 3 | 0 | `00 03` |
| `/dev/hda1` (first IDE disk, first partition) | 3 | 1 | `01 03` |

The following sections create separate floppy images for these two cases. Always regenerate the floppy image after rebuilding the kernel; QEMU will otherwise continue booting the previous build.

## 4. Boot a minimal userspace: Hello from userland

This example does not require a distribution, a C library, a shell, or a dynamic linker. It creates a static 32-bit ELF executable that the kernel runs as PID 1.

### 4.1 Create init

From the source tree:

```bash
mkdir -p test-root/{sbin,dev,proc}
cat > test-init.S <<'ASM'
.section .text
.global _start
_start:
    movl $4, %eax           # sys_write
    movl $1, %ebx           # stdout
    movl $message, %ecx
    movl $message_len, %edx
    int $0x80

1:
    movl $29, %eax          # sys_pause
    int $0x80
    jmp 1b

.section .rodata
message:
    .ascii "Hello from userland!\n"
.set message_len, . - message
ASM

as --32 test-init.S -o test-init.o
ld -m elf_i386 -static -o test-root/sbin/init test-init.o
chmod 755 test-root/sbin/init
file test-root/sbin/init
```

The init process deliberately never exits. Linux cannot continue normally if PID 1 exits. The `pause` syscall keeps it from consuming CPU in a busy loop.

### 4.2 Create device nodes

Linux 2.0.36 predates devtmpfs, so populate the minimal device directory manually:

```bash
sudo mknod -m 600 test-root/dev/console c 5 1
sudo mknod -m 666 test-root/dev/null    c 1 3
sudo mknod -m 666 test-root/dev/tty     c 5 0
sudo mknod -m 600 test-root/dev/tty0    c 4 0
sudo mknod -m 600 test-root/dev/tty1    c 4 1
```

Run these once for a new directory. Existing device nodes can be reused.

### 4.3 Build the ext2 root filesystem image

Create a 32 MiB raw disk image containing an ext2 filesystem directly on the whole disk, without a partition table:

```bash
truncate -s 32M root2036.img
sudo mke2fs -F -t ext2 -O none -I 128 -b 1024 \
    -d test-root root2036.img
```

Use a new image filename if preserving an existing root filesystem. `mke2fs` formats the target and destroys its previous contents.

`-O none` disables modern ext2 feature flags, `-I 128` selects the historical inode size, and `-b 1024` selects 1 KiB blocks. This combination worked with Linux 2.0.36. The filesystem may still report dynamic revision 1; forcing revision 0 is unnecessary for this tested configuration.

### 4.4 Prepare the floppy for `/dev/hda`

```bash
cp arch/i386/boot/bzImage linux2036-hello.img
printf '\x00\x03' | dd of=linux2036-hello.img bs=1 seek=508 conv=notrunc
truncate -s 1440K linux2036-hello.img
```

### 4.5 Boot QEMU

```bash
qemu-system-i386 \
    -machine pc -accel tcg -cpu pentium -m 64M \
    -drive file=linux2036-hello.img,format=raw,if=floppy \
    -drive file=root2036.img,format=raw,if=ide \
    -boot a -vga cirrus -nic none -snapshot \
    -no-reboot -no-shutdown
```

The kernel should decompress, initialize its devices, mount the ext2 root filesystem, and display:

```text
Hello from userland!
```

There is no login prompt or shell in this example. The machine remains running with the init process asleep. Close QEMU when finished.

## 5. Boot an existing root filesystem disk image

For an existing raw IDE disk image with a bootable Linux 2.0-compatible userspace on its first primary partition, use `/dev/hda1` as the root device. The tested example is an installed Red Hat Linux 5.2 (Apollo) image named `redhat52.img` in the parent directory.

The disk image must contain an installed userspace, including an executable `/sbin/init`, compatible libraries and device nodes. A distribution installation ISO is not itself an installed root disk image. Linux 2.0.36 does not support modern ext4 or Btrfs root filesystems.

### 5.1 Optional: install Red Hat 5.2 into a new disk image

Skip this step if you already have an installed root disk image.

Obtain the historical `Apollo-i386.iso` installation CD. One archive used during development was:

<https://ftp.fibranet.cat/Linux/historic/redhat/iso/5.2/Apollo-i386.iso>

Create a new disk only if the target does not already exist:

```bash
if [ ! -e ../redhat52.img ]; then
    qemu-img create -f raw ../redhat52.img 2G
else
    echo 'Disk image already exists; do not overwrite it.'
fi
```

Boot the installer without snapshot mode so the installation persists:

```bash
qemu-system-i386 \
    -machine pc -accel tcg -cpu pentium -m 64M \
    -drive file=../redhat52.img,format=raw,if=ide \
    -cdrom Apollo-i386.iso -boot d \
    -vga cirrus -nic none
```

Install Red Hat 5.2 normally. The tested partition layout was an ext2 root on `/dev/hda1` and swap on `/dev/hda5` inside an extended partition. Shut down the installer or installed system cleanly before opening the disk in another QEMU process.

### 5.2 Prepare the floppy for `/dev/hda1`

```bash
cp arch/i386/boot/bzImage linux2036.img
printf '\x01\x03' | dd of=linux2036.img bs=1 seek=508 conv=notrunc
truncate -s 1440K linux2036.img
```

### 5.3 Boot the installed system with the rebuilt kernel

```bash
qemu-system-i386 \
    -machine pc -accel tcg -cpu pentium -m 64M \
    -drive file=linux2036.img,format=raw,if=floppy \
    -drive file=../redhat52.img,format=raw,if=ide \
    -boot a -vga cirrus -nic none -snapshot \
    -no-reboot -no-shutdown
```

Adjust the disk path to match its actual location. If your root filesystem is on a different partition, adjust the floppy's root device bytes accordingly. The disk's original bootloader is not used in this configuration. The floppy supplies the rebuilt kernel, and the IDE disk supplies the installed userspace.

After logging in, verify the running kernel and userspace:

```bash
uname -a
cat /proc/version
cat /etc/redhat-release
ps aux
cat /proc/mounts
cat /proc/meminfo
```

The clean-checkout test booted Linux 2.0.36 build `#1`, compiled with GCC 16.2.1, and successfully started the Red Hat 5.2 userspace and services.

## 6. Optional serial console

To attach a host serial terminal, add `-serial pty` to the QEMU invocation. QEMU prints the assigned host pseudo-terminal path.

In the installed Red Hat guest, check `/etc/gettydefs` for `DT38400` and add the following line to `/etc/inittab` if no `ttyS0` getty is already configured:

```text
S0:2345:respawn:/sbin/getty ttyS0 DT38400 vt100
```

If root login over serial is desired, add `ttyS0` to `/etc/securetty` if not already present. Then reload init:

```bash
init q
```

On the host, substituting the actual PTY printed by QEMU:

```bash
picocom -b 38400 /dev/pts/1
```

Press Enter to obtain a login prompt. Exit picocom with Ctrl+A followed by Ctrl+X. The tested Red Hat installation used `/sbin/getty`, not `agetty`.

This enables a userspace serial login; it does not redirect early kernel boot messages to serial.

## 7. Notes and troubleshooting

- `-snapshot` discards guest disk writes when QEMU exits. Remove it for intentional persistent configuration changes, preferably after backing up the disk image. Keep it for kernel testing.
- Keep networking disabled (`-nic none`) unless deliberately testing on an isolated network. Red Hat 5.2 contains obsolete network services and unpatched software.
- Do not use a blanket cleanup command that deletes files or directories named `core`. The kernel source contains the legitimate `net/core/` directory. A dependency failure reporting `core: No such file or directory` warrants checking `git status` and restoring tracked source if necessary.
- A clean dependency build can emit historical `needs config` or `doesn't need config` diagnostics without failing. Check the actual exit status rather than treating every diagnostic as fatal.
- If the kernel cannot mount root, verify the root-device bytes, whether the disk has a partition table, and whether IDE and ext2 support are built into the kernel rather than modules.
- For kernel debugging, add `-s` to QEMU and attach `gdb vmlinux` using `target remote localhost:1234`. Add `-S` if the CPU should remain stopped at startup.
- The compatibility changes have been validated for the basic build and boot paths, process enumeration, and procfs. This does not establish that every driver, filesystem, module, or CPU configuration works correctly.
