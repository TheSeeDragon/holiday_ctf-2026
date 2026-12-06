
#include <stdio.h>
char *malloc();
long lseek();
/* kpatch vmunix oldfile newfile: overwrite the first copy of old with new,
   padded with NULs to the same length. (No /sys headers on this system.) */
main(argc, argv)
	int argc; char **argv;
{
	char *buf, obuf[512], nbuf[512];
	int fd, ol, nl, i; long size;
	FILE *o, *n;
	o = fopen(argv[2], "r"); ol = fread(obuf, 1, sizeof obuf, o);
	n = fopen(argv[3], "r"); nl = fread(nbuf, 1, sizeof nbuf, n);
	if (nl > ol) { printf("kpatch: new longer\n"); exit(1); }
	while (nl < ol) nbuf[nl++] = '\0';
	fd = open(argv[1], 2);
	size = lseek(fd, 0L, 2); lseek(fd, 0L, 0);
	buf = malloc((int)size); read(fd, buf, (int)size);
	for (i = 0; i + ol <= size; i++)
		if (bcmp(buf + i, obuf, ol) == 0) {
			lseek(fd, (long)i, 0); write(fd, nbuf, ol);
			printf("kpatch: patched at %d\n", i); exit(0);
		}
	printf("kpatch: not found\n"); exit(1);
}
