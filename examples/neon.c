/* Native PS1 demo. Direct GPU, controller and SPU access without a console SDK. */
typedef unsigned int u32;
typedef unsigned short u16;
typedef unsigned char u8;
#define IO(t,o) (*(volatile t *)(0x1f800000u + (o)))
#define GP0 IO(u32,0x1810)
#define GP1 IO(u32,0x1814)
#define XY(x,y) (((u32)(y)<<16)|((x)&65535))
#define RGB(r,g,b) ((r)|((g)<<8)|((b)<<16))
__asm__(".section .text\n.set noreorder\n.globl boot\nboot:\n"
        "lui $sp,0x801f\nori $sp,$sp,0xff00\nj play\nnop\n.set reorder\n");

static void box(int x,int y,int w,int h,u32 color) {
    GP0=0x60000000|color;
    GP0=XY(x,y);
    GP0=XY(w,h);
}
static u8 send(u8 out) {
    IO(u8,0x1040)=out;
    for (int i=0;i<400;i++) __asm__ volatile("nop");
    return IO(u8,0x1040);
}
static u16 buttons(void) {
    IO(u16,0x104a)=0;
    IO(u16,0x104a)=3;
    send(1);
    u8 id=send(0x42);
    send(0);
    u16 key=send(0);
    key|=(u16)send(0)<<8;
    IO(u16,0x104a)=0;
    return id==0x41 || id==0x73 ? (u16)~key : 0;
}

// Synthesize one short, fading arcade chirp in PS1 ADPCM. No sample assets.
static void sound_init(void) {
    IO(u16,0x1daa)=0x8000;
    IO(u16,0x1d80)=IO(u16,0x1d82)=0x3fff;
    IO(u16,0x1dac)=4;
    IO(u16,0x1da6)=0x1000;
    IO(u16,0x1daa)=0x8010;
    int phase=0;
    for(int block=0;block<160;block++) {
        IO(u16,0x1da8)=(block==159 ? 0x100 : 0) + 1 + block/40;
        for(int i=0;i<7;i++) {
            u16 word=0;
            for(int j=0;j<4;j++) {
                phase=(phase+30+block/3)&4095;
                int v=(phase>>7);
                v=(v<16 ? v : 31-v)-8;
                word|=(v&15)<<(4*j);
            }
            IO(u16,0x1da8)=word;
        }
        if((block&3)==3) {
            IO(u16,0x1daa)=0x8010;
            for(int i=0;i<600;i++) __asm__ volatile("nop");
        }
    }
    IO(u16,0x1daa)=0xc000;
    IO(u16,0x1c00)=IO(u16,0x1c02)=0x3000;
    IO(u16,0x1c06)=0x1000;
    IO(u16,0x1c08)=0x00ff;
    IO(u16,0x1c0a)=0;
}

static void chirp(u16 pitch) {
    IO(u16,0x1c04)=pitch;
    IO(u16,0x1d88)=1;
}

#define INK RGB(20,16,54)
#define MINT RGB(80,255,215)
#define PINK RGB(255,62,131)
#define SUN RGB(255,190,66)
#define WHITE RGB(255,249,221)

static void quad(u32 a,u32 b,u32 c,u32 d,u32 color) {
    GP0=0x28000000|color;
    GP0=a; GP0=b; GP0=c; GP0=d;
}
static void diamond(int x,int y,int r,u32 color) {
    quad(XY(x,y-r/2),XY(x-r,y),XY(x+r,y),XY(x,y+r/2),color);
}

static void skyline(void) {
    box(0,0,320,240,INK);
    for(int i=0;i<30;i++) box(0,4*i,320,4,RGB(28+i*5,18+i*2,70+i*3));
    for(int i=1;i<46;i++) {
        int x=(i*i*17)%320,y=(i*47)%87;
        box(x,y,i%3==1 ? 2 : 1,1,RGB(240,150,213));
    }
    for(int y=-30;y<30;y++) {
        if(y>0 && y%5<2) continue;
        int r=0;
        while((r+1)*(r+1)+y*y<=900) r++;
        box(160-r,51+y,2*r+1,1,RGB(255,129-3*y,99+y));
    }
    for(int i=0;i<32;i++) {
        int h=9+(i*i*37)%44,x=i*10;
        box(x,124-h,10,h,RGB(73,42,115));
        box(x+3,119-h,3,6,RGB(73,42,115));
    }
    for(int i=0;i<20;i++) {
        int h=18+(i*31)%43,x=i*16;
        box(x,146-h,16,h,RGB(34,24,78));
        box(x,146-h,12,2,PINK);
        for(int j=1;j*7<h;j++) box(x+3,146-h+j*7,5,2,RGB(124,82,176));
    }
    for(int i=0;i<12;i++) box(0,148+2*i+i*i/2,320,1,RGB(53,30,100));
    for(int x=-160;x<=480;x+=40)
        quad(XY(160,146),XY(161,146),XY(x,240),XY(x+1,240),RGB(53,30,100));
}

static void robot(int x,int y,int t) {
    diamond(x,y,12,INK);
    y-=4+((t>>3)&1);
    box(x-6,y-11,12,10,WHITE);
    box(x-8,y-9,3,6,SUN);
    box(x+5,y-9,3,6,SUN);
    box(x-4,y-5,8,3,RGB(106,154,229));
    box(x-1,y-25,2,6,INK);
    box(x-2,y-27,4,4,SUN);
    box(x-10,y-19,20,10,INK);
    box(x-8,y-21,16,13,WHITE);
    box(x-7,y-18,14,7,INK);
    box(x-4,y-17,2,4,MINT);
    box(x+2,y-17,2,4,MINT);
}

static int corner(int x,int y) {
    return (x==0 || x==4) && (y==0 || y==4) ? 1<<((x>>2)+(y>>1)) : 0;
}

static void scene(int x,int y,u32 visited,int lamps,int frame) {
    skyline();
    for(int d=0;d<=8;d++) for(int a=0;a<=4;a++) {
        int b=d-a;
        if(b<0 || b>4 || (a&b&1)) continue;
        int u=160+28*(a-b),v=86+14*d;
        int lamp=corner(a,b);
        u32 edge=lamp ? (lamp&lamps ? MINT : SUN) : RGB(87,154,223);
        quad(XY(u-26,v),XY(u,v+13),XY(u-26,v+11),XY(u,v+24),RGB(43,44,122));
        quad(XY(u+26,v),XY(u,v+13),XY(u+26,v+11),XY(u,v+24),RGB(25,29,88));
        diamond(u,v,26,edge);
        diamond(u,v,22,visited&(1u<<(b*5+a)) ? RGB(25,117,152) : RGB(46,52,116));
        if(lamp) {
            diamond(u,v,15,edge);
            diamond(u,v,9,INK);
            if(!(lamp&lamps) && (a!=x || b!=y)) {
                int tip=v-13-((frame>>3)&3);
                diamond(u,tip,8,SUN);
                diamond(u,tip-2,4,WHITE);
            }
        }
    }
    robot(160+(x-y)*28,86+(x+y)*14,frame);
    for(int i=0;i<4;i++) {
        int x0=18+i*17;
        diamond(x0,15,8,lamps&(1<<i) ? MINT : SUN);
        if(!(lamps&(1<<i))) diamond(x0,15,4,INK);
    }
    if(lamps==15) {
        static const u8 glyphs[5][5]={{4,4,4,4,7},{5,5,5,5,7},{4,4,4,4,7},{5,5,5,5,7},{7,4,7,1,7}};
        box(112,21,96,32,MINT);
        box(114,23,92,28,INK);
        for(int i=0;i<5;i++) for(int j=0;j<5;j++) for(int k=0;k<3;k++)
            if(glyphs[i][j]&(4>>k)) box(122+16*i+4*k,27+4*j,4,4,WHITE);
    }
}


// Raw PS1 SIO transfers to the first memory card. Check responses and the
// frame checksum before using any data in the game.
static int sector(int address,u8 *bytes,int write) {
    IO(u16,0x104a)=0;
    IO(u16,0x104a)=3;
    send(0x81);
    send(write ? 0x57 : 0x52);
    send(0); send(0);
    send(address>>8); send(address);
    u8 check=address^(address>>8);
    int ok=1;
    if(write) {
        for(int i=0;i<128;i++) {
            send(bytes[i]);
            check^=bytes[i];
        }
        send(check);
        ok=send(0)==0x5c;
        ok&=send(0)==0x5d;
    } else {
        ok=send(0)==0x5c;
        ok&=send(0)==0x5d;
        ok&=send(0)==(address>>8);
        ok&=send(0)==(address&255);
        for(int i=0;i<128;i++) {
            bytes[i]=send(0);
            check^=bytes[i];
        }
        ok&=send(0)==check;
    }
    ok&=send(0)==0x47;
    IO(u16,0x104a)=0;
    return ok;
}

static u8 checksum(const u8 *data) {
    u8 sum=0;
    for(int i=0;i<127;i++) sum^=data[i];
    return sum;
}

static void clear_frame(u8 *data) {
    for(int i=0;i<128;i++) data[i]=0;
}

// Only claim a free first block or update our own one-block entry.
static int card(int write,u8 *path,int *steps,int *lamps,u32 *visited) {
    static const char id[]="BASOLZ-00501NEON";
    static const char title[]="Puncak Neon";
    u8 entry[128],data[128];
    if(!sector(0,data,0) || data[0]!='M' || data[1]!='C' || data[127]!=checksum(data)) return 0;
    if(!sector(1,entry,0) || entry[127]!=checksum(entry)) return 0;
    int free=entry[0]==0xa0;
    if(!free) {
        if(entry[0]!=0x51 || entry[5]!=32 || entry[8]!=255 || entry[9]!=255) return 0;
        for(unsigned i=0;i<sizeof(id);i++) if(entry[10+i]!=id[i]) return 0;
    }
    if(write) {
        if(free) {
            clear_frame(data);
            data[0]='S'; data[1]='C'; data[2]=0x11; data[3]=1;
            for(unsigned i=0;i<sizeof(title);i++) data[4+i]=title[i];
            data[98]=0xff; data[99]=0x7f;
            data[100]=0xe0; data[101]=0x67;
            if(!sector(64,data,1)) return 0;
            for(int i=0;i<128;i++) {
                int u=i%8,v=i/8;
                data[i]=(v<3 || v>12 || u==0 || u==7) ? 0 :
                    (v<5 || v>10 || u==1 || u==6) ? 0x11 :
                    ((u==2 || u==5) && v>5 && v<10) ? 0x22 : 0;
            }
            if(!sector(65,data,1)) return 0;
        }
        clear_frame(data);
        data[0]='N'; data[1]=1; data[2]=*steps; data[3]=*lamps;
        for(int i=0;i<=*steps;i++) data[4+i]=path[i];
        data[127]=checksum(data);
        if(!sector(68,data,1)) return 0;
        if(!free) return 1;
        clear_frame(entry);
        entry[0]=0x51; entry[5]=32; entry[8]=entry[9]=255;
        for(unsigned i=0;i<sizeof(id);i++) entry[10+i]=id[i];
        entry[127]=checksum(entry);
        return sector(1,entry,1);
    }
    if(free || !sector(68,data,0) || checksum(data)!=data[127] ||
       data[0]!='N' || data[1]!=1 || data[2]>=25 || data[4]!=12) return 0;
    u32 seen=0;
    int allowed=0;
    for(int i=0;i<=data[2];i++) {
        int p=data[i+4],a=p%5,b=p/5;
        if(p>=25 || (a&b&1) || (seen&(1u<<p))) return 0;
        if(i>0) {
            int prev=data[i+3],dx=a-prev%5,dy=b-prev/5;
            if(dx*dx+dy*dy!=1) return 0;
        }
        seen|=1u<<p;
        allowed|=corner(a,b);
    }
    if(data[3]&~allowed) return 0;
    for(int i=0;i<=data[2];i++) path[i]=data[i+4];
    *steps=data[2]; *lamps=data[3]; *visited=seen;
    return 1;
}

void play(void) {
    IO(u16,0x1074)=0;
    IO(u16,0x1048)=13;
    IO(u16,0x104e)=0x88;
    GP1=0;
    GP1=0x08000001;
    GP1=0x06c60260;
    GP1=0x07042018;
    GP0=0xe1000400;
    GP1=0x03000000;
    sound_init();
    u16 old=0;
    int x=2,y=2,lamps=0,frame=0;
    u32 visited=1u<<12;
    u8 path[25]={12};
    int steps=0,feedback=0,ttl=0;
    for(;;) {
        while(!(IO(u16,0x1070)&1)) {}
        IO(u16,0x1070)=0xfffe;
        int offset=(frame&1)*256;
        GP1=0x05000000|((256-offset)<<10);
        GP0=0xe3000000|(offset<<10);
        GP0=0xe4000000|((offset+239)<<10)|319;
        GP0=0xe5000000|(offset<<11);
        u16 held=buttons(), hit=held&~old;
        old=held;
        if(hit&0x9000) {
            int save=!!(hit&0x1000);
            feedback=card(save,path,&steps,&lamps,&visited) ? (save ? 1 : 2) : -1;
            ttl=90;
            x=path[steps]%5; y=path[steps]/5;
            chirp(feedback<0 ? 0x450 : 0x1200);
        } else if(hit&8) {
            ttl=0;
            x=y=2; lamps=steps=0; visited=1u<<12;
        } else if((hit&0x2000) && steps) {
            lamps&=~corner(x,y);
            visited&=~(1u<<path[steps--]);
            x=path[steps]%5; y=path[steps]/5;
            chirp(0x800);
        } else if(lamps!=15) {
            int a=x,b=y;
            if(hit&0x10) b--;
            else if(hit&0x40) b++;
            else if(hit&0x20) a++;
            else if(hit&0x80) a--;
            if(a>=0 && a<=4 && b>=0 && b<=4 && !(a&b&1) && !(visited&(1u<<(b*5+a)))) {
                x=a; y=b;
                path[++steps]=b*5+a;
                visited|=1u<<path[steps];
                chirp(0x1500);
            }
            if((hit&0x4000) && corner(x,y)) {
                lamps|=corner(x,y);
                chirp(lamps==15 ? 0x940 : 0xd00);
            }
        }
        scene(x,y,visited,lamps,frame);
        if(ttl>0) {
            ttl--;
            u32 color=feedback<0 ? PINK : MINT;
            box(282,6,23,20,color);
            box(285,9,17,14,INK);
            for(int n=0;n<5;n++) {
                if(feedback<0) {
                    box(288+2*n,11+2*n,3,3,color);
                    box(296-2*n,11+2*n,3,3,color);
                } else box(293-n,feedback==1 ? 10+n : 20-n,1+2*n,2,color);
            }
            if(feedback>0) box(292,13,3,6,color);
        }
        frame=(frame+1)&255;
    }
}
