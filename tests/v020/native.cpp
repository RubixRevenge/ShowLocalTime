// Each eligible HUD must receive one loader with the configured options. Duplicate events must not add another loader.
// Managed values must be released even when setup or rollback fails.
#define RC_TEST
#include "../../src/v020/Clock.cpp"
#include <cassert>
#include <string>
#include <utility>
#undef assert
#define assert(expr) do { if(!(expr)){fprintf(stderr,"FAIL line %d: %s\n",__LINE__,#expr);ExitProcess(1);} } while(0)
using namespace rc;
namespace {
int registrations=0,acquired=0,released=0,attached=0,loads=0,listeners=0;
std::string fault,menuName="HUDMenu",loaderName;
int loader,info,parent,request;
#if defined(SCW_110)
constexpr auto movieFile="ShowLocalTime110.swf";
constexpr int anchor=1120, topEdge=4;
#elif defined(SCW_023)
constexpr auto movieFile="ShowLocalTime023.swf";
constexpr int anchor=1120, topEdge=4;
#elif defined(SCW_022)
constexpr auto movieFile="ShowLocalTime022.swf";
constexpr int anchor=1120, topEdge=4;
#elif defined(SCW_021)
constexpr auto movieFile="ShowLocalTime021.swf";
constexpr int anchor=1120, topEdge=4;
#else
constexpr auto movieFile="ShowLocalTime020.swf";
constexpr int anchor=0, topEdge=0;
#endif
#ifdef SCW_110
constexpr auto expectedMarker="ShowLocalTime|0|0|24|Both|0|TR|0|0";
constexpr auto customMarker="ShowLocalTime|1|1|37|segments|1";
#elif defined(SCW_023)
constexpr auto expectedMarker="ShowLocalTime|0|0|36|segments|0|TR|0|0";
constexpr auto customMarker="ShowLocalTime|1|1|37|segments|1";
#elif defined(SCW_022)
constexpr auto expectedMarker="ShowLocalTime|0|0|36|segments|0";
constexpr auto customMarker="ShowLocalTime|1|1|37|segments|1";
#else
constexpr auto expectedMarker="ShowLocalTime|0|0|48|$MAIN_Font_Bold|0";
constexpr auto customMarker="ShowLocalTime|1|1|37|My Font|1";
#endif
bool omitMenus=false, rollbackFault=false;
int calls=0;
Listener *failed=nullptr,*blocked=nullptr,*completed=nullptr;
void give(Value& v,void* p,U type=8){
    assert(!v.iface);v.iface=&parent;v.type=type|64;v.obj=p;acquired++;
}
void release(void*,Value* v,void* p){assert(v->obj==p && (v->type&64));released++;}
bool set(void*,void* p,const char* key,const Value& v,bool display){
    assert(display && p==&loader);
    if(fault==key)return false;
    if(!strcmp(key,"name"))loaderName=v.text;
    if(!strcmp(key,"mouseEnabled")||!strcmp(key,"mouseChildren"))assert(v.type==2 && !v.flag);
    if(!strcmp(key,"x"))assert(v.num+anchor==cfg.x);
    if(!strcmp(key,"y"))assert(v.num+topEdge==cfg.y);
    return true;
}
bool get(void*,void* p,const char* k,Value* v,bool){
    std::string key=k;
    if(fault==key)return false;
    if(p==&loader && key=="contentLoaderInfo")give(*v,&info);
    else return false;
    return true;
}
bool invoke(void*,void* p,Value*,const char* k,const Value* a,size_t n,bool){
    std::string key=k;
    if(fault==key)return false;
    if(key=="addEventListener"){
        assert(p==&info && n==2);
        if(fault==a[0].text)return false;
        if(!strcmp(a[0].text,"complete"))completed=static_cast<Listener*>(a[1].obj);
        else if(!strcmp(a[0].text,"securityError"))blocked=static_cast<Listener*>(a[1].obj);
        else failed=static_cast<Listener*>(a[1].obj);
        listeners++;return true;
    }
    assert(key=="load" && p==&loader && n==1 && a->obj==&request && attached==1);loads++;return true;
}
void create(void*,Value* out,const char* key,const Value* a,U n){
    if(fault==key)return;
    if(!strcmp(key,"flash.display.Loader"))give(*out,&loader,10);
    else {assert(!strcmp(key,"flash.net.URLRequest") && n==1 && !strcmp(a->text,movieFile));give(*out,&request);}
}
void make(void*,Value* out,Listener* fn,void*){if(fault!="function")give(*out,fn,11);}
bool call(void*,const char* key,Value* out,const Value* a,U n){
    assert(n==1); ++calls;
    if(fault==key)return false;
    if(!strcmp(key,"root.getChildByName")){
        if(fault=="ambiguous")out->type=5;
        else if(attached && loaderName==a->text)give(*out,&loader,10);
        else out->type=1;
    }else if(!strcmp(key,"root.addChild")){assert(a->obj==&loader && !attached);attached++;}
    else {assert(!strcmp(key,"root.removeChild") && attached==1);if(rollbackFault)return false;attached--;}
    return true;
}
const char* name(void*){return menuName.c_str();}
void reg(void(*f)(void*)){assert(f==movie);registrations++;}
MenuAPI mockMenus{2,reg};
void* query(U i){assert(i==3);return omitMenus?nullptr:&mockMenus;}
bool synthetic(const wchar_t*){api={release,set,invoke,get};return true;}
}
int wmain(int argc,wchar_t** argv){
    assert(argc==5);
    wcscpy_s(logPath,L"synthetic.log");
    wchar_t missing[1024]{};
    assert(GetFullPathNameW(L"absent-clock.ini",1024,missing,nullptr));
    wcscpy_s(ini,missing);settings();
#ifdef RC_CORNERS
    // The binary fallback stays at 36 when there is no INI.
    assert(!strcmp(cfg.marker,"ShowLocalTime|0|0|36|segments|0|TR|0|0") && enabled("HUDMenu"));
#else
    assert(cfg.x==1840 && cfg.y==72 && cfg.size==48 && !cfg.twelve && !cfg.seconds && enabled("HUDMenu"));
#endif
    wcscpy_s(ini,argv[2]);settings();
    assert(!strcmp(cfg.marker,expectedMarker));
#ifdef SCW_110
    assert(cfg.size==24 && cfg.x==1884 && cfg.y==36 && !cfg.twelve && !cfg.seconds && !cfg.solid);
#elif defined(SCW_022) || defined(SCW_023)
    assert(cfg.size==36 && cfg.x==1920-cfg.size && cfg.y==cfg.size);
#endif
    assert(!enabled("MainMenu") && !enabled("PauseMenu") && enabled("HUDMenu") && !enabled("FaderMenu") && !enabled("LoadingMenu"));
    assert(!enabled("InventoryMenu") && !enabled(nullptr));
    wchar_t custom[1024]{};
    assert(GetFullPathNameW(L"options.ini",1024,custom,nullptr));
    wcscpy_s(ini,custom);
    FILE* file=nullptr;
    assert(!_wfopen_s(&file,ini,L"wb"));
    fputs("[Clock]\nUse12Hour=1\nShowSeconds=1\nSize=37\nSolidBackground=1\nFont=My Font\nX=-7\nY=17\n[Menus]\nHUDMenu=0\nInventoryMenu=1\n",file);
    fclose(file);settings();
    assert(!strcmp(cfg.marker,customMarker) && cfg.x==-7 && cfg.y==17 && !enabled("HUDMenu") && !enabled("InventoryMenu"));
    printf("OPTIONS %s\n",cfg.marker);
    assert(WritePrivateProfileStringW(L"Clock",L"Size",L"888",ini));
    assert(WritePrivateProfileStringW(L"Clock",L"Use12Hour",L"zzz",ini));
    assert(WritePrivateProfileStringW(L"Clock",L"Font",L"invalid|font",ini));
    assert(WritePrivateProfileStringW(L"Clock",L"SolidBackground",L"2",ini));
    settings();assert(cfg.size==48 && !cfg.twelve && !cfg.solid);
#if defined(SCW_022) || defined(RC_CORNERS)
    assert(!strcmp(cfg.marker,"ShowLocalTime|0|1|48|segments|0"));
#else
    assert(!strcmp(cfg.font,"$MAIN_Font_Bold"));
#endif
#ifdef RC_CORNERS
    auto write=[](const wchar_t* key,const wchar_t* value){
        assert(WritePrivateProfileStringW(L"Clock",key,value,ini));
    };
    // Planet selection is case insensitive. Unsupported sources preserve PC mode.
    write(L"TimeSource",L"pLaNeT");write(L"Corner",L"TopRight");settings();
    assert(!strcmp(cfg.marker,"ShowLocalTime|0|1|36|Planet|0|TR|0|0"));
    printf("PLANET %s\n",cfg.marker);
    // Both preserves placement and format through the native-to-movie handoff.
    write(L"TimeSource",L"bOtH");settings();
    assert(!strcmp(cfg.marker,"ShowLocalTime|0|1|36|Both|0|TR|0|0"));
    printf("BOTH %s\n",cfg.marker);
    // Keep a separately configured PC fixture for full-day single-row checks.
    write(L"TimeSource",L"PC");write(L"Size",L"24");write(L"ShowSeconds",L"0");settings();
    assert(!strcmp(cfg.marker,"ShowLocalTime|0|0|24|segments|0|TR|0|0"));
    printf("PC %s\n",cfg.marker);
    write(L"Size",L"888");write(L"ShowSeconds",L"1");
    write(L"TimeSource",L"UTC");settings();
    assert(!strcmp(cfg.marker,"ShowLocalTime|0|1|36|segments|0|TR|0|0"));
    write(L"XOffset",L"-24");write(L"YOffset",L"+12");
    for(auto pair:{std::pair{L"TopLeft","TL"},std::pair{L"TopRight","TR"},
                   std::pair{L"BottomLeft","BL"},std::pair{L"bottomRIGHT","BR"}}){
        write(L"Corner",pair.first);settings();
        assert(cfg.x==1884 && cfg.y==36 && cfg.size==36);
        assert(cfg.marker==std::string("ShowLocalTime|0|1|36|segments|0|")+pair.second+"|-24|12");
    }
    write(L"Corner",L"Middle");write(L"XOffset",L"3px");write(L"YOffset",L"8193");settings();
    assert(!strcmp(cfg.marker,"ShowLocalTime|0|1|36|segments|0|TR|0|0"));
    write(L"Size",L"96");write(L"XOffset",L"8192");write(L"YOffset",L"-8192");settings();
    assert(!strcmp(cfg.marker,"ShowLocalTime|0|1|96|segments|0|TR|8192|-8192"));
    puts("PASS corner settings, signed offsets, bounds, defaults and legacy X/Y");
#endif
    wcscpy_s(ini,argv[2]);
    Host h{sfse,game,1,query};
    auto test=[&](){return start<synthetic>(&h,argv[1],argv[3]);};
    assert(!start<synthetic>(nullptr,argv[1],argv[3]));
    --h.runtime;assert(!test());++h.runtime;
    ++h.extender;assert(!test());--h.extender;
    --h.api;assert(!test());++h.api;
    h.query=nullptr;assert(!test());h.query=query;
    omitMenus=true;assert(!test());omitMenus=false;
    mockMenus.version=1;assert(!test());mockMenus.version=2;
    mockMenus.reg=nullptr;assert(!test());mockMenus.reg=reg;
    assert(!start<synthetic>(&h,L"absent",argv[3]));
    assert(!start<synthetic>(&h,ini,argv[3]));
    assert(!start<>(&h,argv[1],L"absent") && !start<>(&h,argv[1],ini));
    assert(!start<synthetic>(&h,argv[4],argv[3])); // structurally intact, wrong bytes
    HANDLE denied=CreateFileW(argv[1],GENERIC_READ,0,nullptr,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,nullptr);
    assert(denied!=INVALID_HANDLE_VALUE && !test());CloseHandle(denied);
    if(wcscmp(argv[3],L"-")!=0){
        U ids[4]{};assert(database(argv[3],ids));
        assert(ids[0]==0x33524a0 && ids[1]==0x3352c90 && ids[2]==0x33530b0 && ids[3]==0x33528a0);
    }
    assert(!registrations && test() && test() && registrations==1);
    // A lost log sink must not change admission or duplicate registration.
    wcscpy_s(logPath,L"missing-folder\\synthetic.log");
    assert(test() && registrations==1);
    wcscpy_s(logPath,L"synthetic.log");
    assert(!strcmp(cfg.marker,expectedMarker));
    void *mt[4]{},*rt[58]{},*menu[18]{},*view[4]{},*root[1]{rt};
    mt[3]=reinterpret_cast<void*>(name);
    rt[46]=reinterpret_cast<void*>(create);rt[48]=reinterpret_cast<void*>(make);rt[57]=reinterpret_cast<void*>(call);
    menu[0]=mt;movie(nullptr);movie(menu);menu[17]=view;movie(menu);view[3]=root;
    // An old INI may enable startup menus. Exercise the actual gate before view access.
    wcscpy_s(ini,custom);
    for(auto key:{L"MainMenu",L"LoadingMenu",L"FaderMenu",L"PauseMenu",L"InventoryMenu"})
        assert(WritePrivateProfileStringW(L"Menus",key,L"1",ini));
    for(auto other:{"MainMenu","LoadingMenu","FaderMenu","PauseMenu","InventoryMenu","HUDMenu","SpaceshipHudMenu"}){
        menuName=other;
        movie(menu);
        assert(!calls && !acquired);
    }
    wcscpy_s(ini,argv[2]);
    menuName="HUDMenu";
    for(auto f:{"root.getChildByName","ambiguous","flash.display.Loader","name","mouseEnabled","mouseChildren",
                "x","y","flash.net.URLRequest","contentLoaderInfo","function","ioError","securityError",
                "complete","root.addChild","load"}){
        fault=f;movie(menu);assert(!attached && !loads && acquired==released);
    }
    // An uncertain removal must not lead to a second loader over the first.
    rollbackFault=true;movie(menu);assert(attached && !loads);
    fault.clear();movie(menu);assert(attached==1 && !loads);
    rollbackFault=false;attached=0; // synthetic fresh HUD
    for(int i=0;i<100;i++){
        listeners=0;
        movie(menu);movie(menu);
        assert(attached==1 && loads==i+1 && listeners==3 && failed && blocked && completed);
        assert(acquired==released && loaderName==cfg.marker);
        if(!i){
            printf("LOADER %s\n",loaderName.c_str());
            Params ev{};
            const int n=acquired;
            completed->Call(ev);failed->Call(ev);blocked->Call(ev);
            assert(n==acquired && attached==1 && acquired==released);
        }
        attached=0;
    }
    printf("PASS native host: 100 HUDs, duplicate events, 16 faults, rollback failure, 7 menu exclusions, %d/%d managed values released\n",released,acquired);
}
