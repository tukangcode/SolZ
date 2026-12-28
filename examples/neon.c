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
    int steps=0;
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
        if(hit&8) {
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
        frame=(frame+1)&255;
    }
}
