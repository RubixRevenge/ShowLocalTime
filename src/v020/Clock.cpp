// ShowLocalTime: Steam 1.16.244 and SFSE 0.2.21 only.
// The version-specific ABI surface is isolated here. See tests/layout.cpp.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <shlobj.h>
#include <bcrypt.h>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <cstddef>
#include <atomic>
#include <cwchar>

namespace rc {
using U = uint32_t;
constexpr U game=0x01100F40, sfse=0x00020150;
// One loader implementation for the 0.2.x line. The original build remains selectable.
#if defined(SCW_023) || defined(SCW_110)
#define RC_CORNERS
#endif
#if defined(SCW_110)
constexpr U version=0x01010000;
constexpr int localRight=1120, localTop=4;
#define RC_MOVIE "ShowLocalTime110.swf"
constexpr auto logFormat=L"%ls\\ShowLocalTime110.log";
constexpr auto movieFormat=L"%ls\\Data\\Interface\\ShowLocalTime110.swf";
constexpr auto initText="ShowLocalTime 1.1.0 HUD-only initialization";
#define RC_ID "SLT110"
#elif defined(SCW_023)
constexpr U version=0x00020030;
constexpr int localRight=1120, localTop=4;
#define RC_MOVIE "ShowLocalTime023.swf"
constexpr auto logFormat=L"%ls\\ShowLocalTime023.log";
constexpr auto movieFormat=L"%ls\\Data\\Interface\\ShowLocalTime023.swf";
constexpr auto initText="ShowLocalTime 0.2.3 HUD-only initialization";
#define RC_ID "RC023"
#elif defined(SCW_022)
constexpr U version=0x00020020;
constexpr int localRight=1120, localTop=4;
#define RC_MOVIE "ShowLocalTime022.swf"
constexpr auto logFormat=L"%ls\\ShowLocalTime022.log";
constexpr auto movieFormat=L"%ls\\Data\\Interface\\ShowLocalTime022.swf";
constexpr auto initText="ShowLocalTime 0.2.2 HUD-only initialization";
#define RC_ID "RC022"
#elif defined(SCW_021)
constexpr U version=0x00020010;
constexpr int localRight=1120, localTop=4;
#define RC_MOVIE "ShowLocalTime021.swf"
constexpr auto logFormat=L"%ls\\ShowLocalTime021.log";
constexpr auto movieFormat=L"%ls\\Data\\Interface\\ShowLocalTime021.swf";
constexpr auto initText="ShowLocalTime 0.2.1 HUD-only initialization";
#define RC_ID "RC021"
#else
constexpr U version=0x00020000;
constexpr int localRight=0, localTop=0;
#define RC_MOVIE "ShowLocalTime020.swf"
constexpr auto logFormat=L"%ls\\ShowLocalTime020.log";
constexpr auto movieFormat=L"%ls\\Data\\Interface\\ShowLocalTime020.swf";
constexpr auto initText="ShowLocalTime 0.2.0 HUD-only initialization";
#define RC_ID "RC020"
#endif
struct Descriptor {
    U format, version;
    char name[256], author[256];
    U address, structure, games[16], minimum, reserved[2];
};
static_assert(sizeof(Descriptor)==0x25c && offsetof(Descriptor,games)==0x210);
struct Host { U extender, runtime, api; void* (*query)(U); };
struct MenuAPI { U version; void (*reg)(void(*)(void*)); };
struct Settings {
    int x=1840, y=72, size=48, twelve=0, seconds=0, solid=0;
#if !defined(SCW_022) && !defined(RC_CORNERS)
    char font[80]="$MAIN_Font_Bold";
#endif
    char marker[160]{};
};
Settings cfg;
wchar_t ini[1024]{}, logPath[1024]{};
std::atomic_bool registered=false;
void log(const char* event,const char* menu="") {
    static std::atomic<U> sequence=0;
    U id=++sequence;
    if(id>512)return;
    if(id==512)event="Run diagnostic limit reached";
    SYSTEMTIME t{}; GetLocalTime(&t);
    char line[512]{};
    int n=_snprintf_s(line,sizeof line,_TRUNCATE,"%04d-%02d-%02d %02d:%02d:%02d [%lu] " RC_ID "/%u %.100s %.180s\r\n",
        t.wYear,t.wMonth,t.wDay,t.wHour,t.wMinute,t.wSecond,GetCurrentProcessId(),id,menu,event);
    if(n<=0) return;
    HANDLE f=CreateFileW(logPath,FILE_APPEND_DATA|FILE_READ_ATTRIBUTES,FILE_SHARE_READ|FILE_SHARE_WRITE,nullptr,OPEN_ALWAYS,FILE_ATTRIBUTE_NORMAL,nullptr);
    DWORD written=0;
    LARGE_INTEGER bytes{};
    if(f==INVALID_HANDLE_VALUE || !GetFileSizeEx(f,&bytes) || bytes.QuadPart>4*1024*1024-n ||
       !WriteFile(f,line,n,&written,nullptr) || written!=DWORD(n)) OutputDebugStringA(line);
    if(f!=INVALID_HANDLE_VALUE) CloseHandle(f);
}
bool fail(const char* msg){ log(msg);return false; }
bool ioFailure(const char* msg,DWORD code){
    char detail[48]{};
    sprintf_s(detail,"win32=%lu; registration skipped",code);
    log(msg,detail);
    return false;
}
bool paths(wchar_t* asset,wchar_t* db) {
    PWSTR documents=nullptr;
    if(SUCCEEDED(SHGetKnownFolderPath(FOLDERID_Documents,0,nullptr,&documents))) {
        wchar_t dir[1024]{};
        if(_snwprintf_s(dir,_countof(dir),_TRUNCATE,L"%ls\\My Games\\Starfield\\SFSE\\Logs",documents)>0
           && wcslen(dir)<990) {
            SHCreateDirectoryExW(nullptr,dir,nullptr);
            swprintf_s(logPath,logFormat,dir);
        }
        CoTaskMemFree(documents);
    }
    wchar_t base[1024]{};
    DWORD n=GetModuleFileNameW(nullptr,base,1024);
    if(!n || n>=900) return false;
    auto last=wcsrchr(base,L'\\'); if(!last) return false;
    *last=0;
    swprintf_s(ini,L"%ls\\Data\\SFSE\\Plugins\\ShowLocalTime.ini",base);
    swprintf_s(asset,1024,movieFormat,base);
    swprintf_s(db,1024,L"%ls\\Data\\SFSE\\Plugins\\versionlib-1-16-244-0.bin",base);
    return true;
}
int number(const wchar_t* section,const wchar_t* key,int fallback,int lo,int hi) {
    wchar_t raw[32]{};
    auto n=GetPrivateProfileStringW(section,key,L"",raw,32,ini);
    if(!n) return fallback;
    wchar_t* end=nullptr;
    long v=wcstol(raw,&end,10);
    if(n>=31 || end==raw || *end || v<lo || v>hi) {log("Invalid numeric setting; default used");return fallback;}
    return int(v);
}
void settings() {
    cfg=Settings{};
#ifdef RC_CORNERS
    // Keep an old X/Y file in absolute mode. A named corner takes precedence.
    wchar_t corner[32]{}, value[32]{};
    const auto length=GetPrivateProfileStringW(L"Clock",L"Corner",L"",corner,32,ini);
    const bool legacy=!length && (GetPrivateProfileStringW(L"Clock",L"X",L"",value,32,ini)
                              || GetPrivateProfileStringW(L"Clock",L"Y",L"",value,32,ini));
    const char* code="TR";
    if(!_wcsicmp(corner,L"TopLeft"))code="TL";
    else if(!_wcsicmp(corner,L"BottomLeft"))code="BL";
    else if(!_wcsicmp(corner,L"BottomRight"))code="BR";
    else if(length && _wcsicmp(corner,L"TopRight"))log("Unknown Corner, using TopRight");
    if(!legacy) {
        // Initial loader translation is the Size36 reference. Placement is movie-owned.
        cfg.x=1884; cfg.y=36;
        cfg.size=number(L"Clock",L"Size",36,8,96);
    } else
#endif
    {
        cfg.x=number(L"Clock",L"X",1840,-8192,8192);
        cfg.y=number(L"Clock",L"Y",72,-8192,8192);
        cfg.size=number(L"Clock",L"Size",48,8,96);
    }
    cfg.twelve=number(L"Clock",L"Use12Hour",0,0,1);
    cfg.seconds=number(L"Clock",L"ShowSeconds",0,0,1);
    cfg.solid=number(L"Clock",L"SolidBackground",0,0,1);
#if defined(SCW_022) || defined(RC_CORNERS)
    // Keep the original marker for PC time and INIs without TimeSource.
    wchar_t source[32]{};
    GetPrivateProfileStringW(L"Clock",L"TimeSource",L"PC",source,32,ini);
    const bool planet=!_wcsicmp(source,L"Planet");
    const bool both=!_wcsicmp(source,L"Both");
    if(!planet && !both && _wcsicmp(source,L"PC"))log("Unknown TimeSource, using PC");
    const char* mode=planet ? "Planet" : both ? "Both" : "segments";
#ifdef RC_CORNERS
    if(!legacy) {
        const int dx=number(L"Clock",L"XOffset",0,-8192,8192);
        const int dy=number(L"Clock",L"YOffset",0,-8192,8192);
        sprintf_s(cfg.marker,"ShowLocalTime|%d|%d|%d|%s|%d|%s|%d|%d",
                  cfg.twelve,cfg.seconds,cfg.size,mode,cfg.solid,code,dx,dy);
    } else
#endif
    {
        // The six-field marker preserves absolute placement for earlier INIs.
        sprintf_s(cfg.marker,"ShowLocalTime|%d|%d|%d|%s|%d",cfg.twelve,cfg.seconds,cfg.size,mode,cfg.solid);
    }
#else
    wchar_t font[80]{};
    auto n=GetPrivateProfileStringW(L"Clock",L"Font",L"$MAIN_Font_Bold",font,80,ini);
    bool valid=n>0 && n<79;
    for(U i=0;i<n;i++) valid=valid && font[i]>=32 && font[i]<=126 && font[i]!=L'|';
    if(valid){for(U i=0;i<=n;i++)cfg.font[i]=char(font[i]);}
    else log("Invalid font; default used");
    sprintf_s(cfg.marker,"ShowLocalTime|%d|%d|%d|%s|%d",cfg.twelve,cfg.seconds,cfg.size,cfg.font,cfg.solid);
#endif
    log(cfg.marker);
}
bool enabled(const char* name) {
    if(!name || !*name) return false;
    wchar_t key[128]{};
    if(!MultiByteToWideChar(CP_UTF8,MB_ERR_INVALID_CHARS,name,-1,key,128) || wcspbrk(key,L"=[]\r\n")) return false;
    // HUD only: stale INI settings must never opt startup movies back in.
    if(_wcsicmp(key,L"HUDMenu"))return false;
    constexpr bool defaultOn=true;
    return number(L"Menus",key,defaultOn,0,1)!=0;
}

struct Value;
using Release=void(*)(void*,Value*,void*);
using Get=bool(*)(void*,void*,const char*,Value*,bool);
using Set=bool(*)(void*,void*,const char*,const Value&,bool);
using Invoke=bool(*)(void*,void*,Value*,const char*,const Value*,size_t,bool);
struct Functions {Release release; Set set; Invoke invoke; Get get;};
Functions api{};
struct Value {
    void *prev{},*next{},*iface{};
    U type{},pad{};
    union {void* obj=nullptr; const char* text; double num; bool flag;};
    size_t aux{};
    Value()=default;
    Value(const Value&)=delete;
    Value& operator=(const Value&)=delete;
    explicit Value(const char* s):type(6),text(s){}
    explicit Value(double v):type(5),num(v){}
    explicit Value(bool v):type(2),flag(v){}
    ~Value(){if((type&64) && iface) api.release(iface,this,obj);}
    bool display() const {return (type&143)==10;}
    bool object() const {return iface && obj && (display() || (type&143)==8);}
    bool set(const char* key,const Value& v){return object() && api.set(iface,obj,key,v,display());}
    bool get(const char* key,Value& out) {return object() && api.get(iface,obj,key,&out,display());}
    bool run(const char* method,const Value* args,size_t n){return object() && api.invoke(iface,obj,nullptr,method,args,n,display());}
};
static_assert(sizeof(Value)==48 && offsetof(Value,type)==24 && offsetof(Value,aux)==40);
template<class T> T read(void* p,size_t off) {
    T v{}; memcpy(&v,static_cast<unsigned char*>(p)+off,sizeof(v));return v;
}
template<class Fn> Fn method(void* p,size_t index) {
    return read<Fn>(read<void*>(p,0),index*sizeof(void*));
}
using Create=void(*)(void*,Value*,const char*,const Value*,U);
using Call=bool(*)(void*,const char*,Value*,const Value*,U);

// SFSE keeps this plugin resident. One module-owned reference on each handler.
// Flash holds its own function references. Never retain a movie or GFx value.
struct Params {Value* result; void* view; Value *self,*all,*args; U count;void* user;};
static_assert(sizeof(Params)==56 && offsetof(Params,args)==32);
struct Listener {
    volatile int32_t refs=1;
    virtual ~Listener()=default;
    virtual void Call(const Params& event)=0;
};
static_assert(sizeof(Listener)==16);
// These load-only status handlers never read a movie, field or event argument.
// A failed asynchronous request leaves the owned, inert loader for HUD teardown.
struct Notice final: Listener {
    const char* message;
    explicit Notice(const char* text):message(text){}
    void Call(const Params&) override { log(message,"HUDMenu"); }
};
Notice onFailure("SWF ioError; no retry on this HUD");
Notice onSecurity("SWF securityError; no retry on this HUD");
Notice onComplete("SWF complete; display unverified");
using MakeFunction=void(*)(void*,Value*,Listener*,void*);
bool listen(void* root,Value& loader){
    Value info;
    if(!loader.get("contentLoaderInfo",info) || !info.object())return fail("LoaderInfo unavailable");
    auto make=method<MakeFunction>(root,0x30);
    auto attach=[&](const char* event,Listener& sink){
        Value args[2]{Value(event),Value()};
        make(root,&args[1],&sink,nullptr);
        if(args[1].iface && args[1].obj && info.run("addEventListener",args,2))return true;
        log("Loader event registration failed",event);
        return false;
    };
    return attach("ioError",onFailure) && attach("securityError",onSecurity) &&
           attach("complete",onComplete);
}
void movie(void* menu) {
    if(!menu) return;
    const char* name=method<const char*(*)(void*)>(menu,3)(menu);
    if(!enabled(name)){
        if(name && (!_stricmp(name,"MainMenu") || !_stricmp(name,"FaderMenu") ||
           !_stricmp(name,"LoadingMenu") || !_stricmp(name,"PauseMenu")))log("Skipped before movie access",name);
        return;
    }
    void* view=read<void*>(menu,0x88);
    void* root=view ? read<void*>(view,0x18) : nullptr;
    if(!root){log("No movie root; skipped",name);return;}
    auto call=method<Call>(root,0x39);
    auto create=method<Create>(root,0x2e);
    Value marker(cfg.marker), previous;
    if(!call(root,"root.getChildByName",&previous,&marker,1)){log("Cannot query display list",name);return;}
    if(previous.object()){log("Existing marker; left untouched",name);return;}
    if((previous.type&143)>1){log("Ambiguous display lookup; skipped",name);return;}
    Value loader,request,url(RC_MOVIE);
    create(root,&loader,"flash.display.Loader",nullptr,0);
    if(!loader.display() || !loader.object() || !loader.set("name",marker) || !loader.set("mouseEnabled",Value(false))
       || !loader.set("mouseChildren",Value(false)) || !loader.set("x",Value(double(cfg.x-localRight)))
       || !loader.set("y",Value(double(cfg.y-localTop)))) {log("Loader creation or setup failed",name);return;}
    create(root,&request,"flash.net.URLRequest",&url,1);
    if(!request.object()){log("URLRequest creation failed",name);return;}
    if(!listen(root,loader)){log("Cannot register load listeners; skipped",name);return;}
    if(!call(root,"root.addChild",nullptr,&loader,1)){log("addChild failed",name);return;}
    if(!loader.run("load",&request,1)){
        bool ok=call(root,"root.removeChild",nullptr,&loader,1);
        log(ok?"load failed; removed":"load failed; removal unconfirmed",name);return;
    }
    log("SWF requested; visibility unverified",name);
}
// Bind only entries from the exact database reviewed in SCW-001.
bool database(const wchar_t* path,U (&rva)[4]) {
    constexpr BYTE expected[32]={0x29,0x9e,0xa1,0xb4,0xda,0x35,0xb4,0x2e,0x9b,0xf1,0xb8,0xed,0x94,0xfa,0x98,0x06,0x94,0xa4,0xdc,0xbe,0xbf,0xc7,0x69,0x32,0x01,0x61,0x9c,0x4c,0x08,0xfa,0x49,0xd8};
    constexpr DWORD length=5099968;
    HANDLE f=CreateFileW(path,GENERIC_READ,FILE_SHARE_READ,nullptr,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,nullptr);
    if(f==INVALID_HANDLE_VALUE) return ioFailure("Cannot open Address Library v5",GetLastError());
    LARGE_INTEGER size{};DWORD got=0;
    BYTE* data=static_cast<BYTE*>(HeapAlloc(GetProcessHeap(),0,length));
    bool ok=data && GetFileSizeEx(f,&size) && size.QuadPart==length &&
        ReadFile(f,data,length,&got,nullptr) && got==length;
    CloseHandle(f);
    BYTE hash[32]{};
    ok=ok && BCryptHash(BCRYPT_SHA256_ALG_HANDLE,nullptr,0,data,length,hash,32)>=0 &&
        memcmp(expected,hash,32)==0;
    if(ok){
        constexpr U ids[]={169746,169749,169750,169748};
        for(int i=0;i<4;i++)rva[i]=read<U>(data,96+4*ids[i]);
    }
    if(data)HeapFree(GetProcessHeap(),0,data);
    if(!ok)return fail("Address Library unreadable or differs from qualified hash");
    return true;
}
bool resolve(const wchar_t* path){
    U rva[4]{};
    if(!database(path,rva))return false;
    auto base=reinterpret_cast<uintptr_t>(GetModuleHandleW(nullptr));
    for(U offset:rva){
        MEMORY_BASIC_INFORMATION m{};
        DWORD64 image=0;
        auto ptr=base+offset;
        if(!VirtualQuery(reinterpret_cast<void*>(ptr),&m,sizeof(m)) ||
            uintptr_t(m.AllocationBase)!=base || m.State!=MEM_COMMIT || m.Type!=MEM_IMAGE ||
            (m.Protect & PAGE_GUARD) || !(m.Protect&(PAGE_EXECUTE_READ|PAGE_EXECUTE_WRITECOPY|PAGE_EXECUTE_READWRITE)))
            return fail("Address Library target outside executable image");
        auto entry=RtlLookupFunctionEntry(ptr,&image,nullptr);
        if(!entry || image!=base || entry->BeginAddress!=offset) return fail("Function boundary mismatch");
    }
    api={reinterpret_cast<Release>(base+rva[0]),reinterpret_cast<Set>(base+rva[1]),reinterpret_cast<Invoke>(base+rva[2]),reinterpret_cast<Get>(base+rva[3])};
    return true;
}
template<auto bind=resolve>
bool start(const Host* h,const wchar_t* asset,const wchar_t* db) {
    if(!h)return fail("Missing SFSE host");
    char observed[128]{};
    sprintf_s(observed,"game=%08X sfse=%08X interface=%u",h->runtime,h->extender,h->api);
    log("SFSE host",observed);
    if(h->api!=1 || h->runtime!=game || h->extender!=sfse || !h->query)
        return fail("Requires Steam 1.16.244, SFSE 0.2.21, interface 1");
    if(registered.load())return true;
    auto menus=static_cast<MenuAPI*>(h->query(3));
    if(!menus)return fail("Missing SFSE menu interface");
    if(menus->version!=2)return fail("Requires SFSE menu interface 2");
    if(!menus->reg)return fail("Missing SFSE menu registration function");
    HANDLE f=CreateFileW(asset,GENERIC_READ,FILE_SHARE_READ,nullptr,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,nullptr);
    if(f==INVALID_HANDLE_VALUE)return ioFailure("Cannot read Data/Interface/" RC_MOVIE,GetLastError());
    BYTE header[8192]{}, hash[32]{};
    constexpr BYTE expectedWidget[]={
#include "widget_hash.inc"
    };
    static_assert(sizeof(expectedWidget)==32);
    DWORD got=0;
    LARGE_INTEGER size{};
    bool ok=ReadFile(f,header,sizeof(header),&got,nullptr) && got>32 && !memcmp(header,"FWS",3) &&
        GetFileSizeEx(f,&size) && size.QuadPart==read<U>(header,4) && size.QuadPart==got &&
        BCryptHash(BCRYPT_SHA256_ALG_HANDLE,nullptr,0,header,got,hash,32)>=0 && !memcmp(hash,expectedWidget,32);
    CloseHandle(f);
    if(!ok)return fail("Clock SWF invalid, unreadable or mismatched; restore matching package");
    if(!bind(db))return false;
    settings();
    if(!registered.exchange(true)) menus->reg(movie);
    log("Menu callback registered; awaiting HUDMenu");
    return true;
}
}
#ifndef RC_TEST
extern "C" __declspec(dllexport) constinit const rc::Descriptor SFSEPlugin_Version{
    1,rc::version,"ShowLocalTime","Rubix Engineering",4,0,{rc::game},rc::sfse,{0,0}
};
extern "C" __declspec(dllexport) bool SFSEPlugin_Load(const rc::Host* h) {
    wchar_t asset[1024]{},db[1024]{};
    if(!rc::paths(asset,db))return rc::fail("Cannot resolve game paths");
    rc::log(rc::initText);
    const bool ready=rc::start(h,asset,db);
    rc::log(ready?"Initialization accepted; rendering pending":"Initialization refused");
    return ready;
}
#endif
