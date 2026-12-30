// Reject incompatible address data and foreign executables, and recover when valid data becomes available again.
// Additional checks on a round-tripped DLL and isolated database fixtures.
// Load the PE without calling the SFSE entry (would request real game resources).
#define RC_TEST
#if defined(SCW_110)
#include "../src/v020/Clock.cpp"
constexpr unsigned expectedVersion=0x01010000;
#elif defined(SCW_023)
#include "../src/v020/Clock.cpp"
constexpr unsigned expectedVersion=0x20030;
#elif defined(SCW_022)
#include "../src/v020/Clock.cpp"
constexpr unsigned expectedVersion=0x20020;
#elif defined(SCW_021)
#include "../src/v020/Clock.cpp"
constexpr unsigned expectedVersion=0x20010;
#elif defined(SCW_020)
#include "../src/v020/Clock.cpp"
constexpr unsigned expectedVersion=0x20000;
#else
#include "../src/Clock.cpp"
constexpr unsigned expectedVersion=65584;
#endif
#include <vector>
#define CHECK(x) do {if(!(x)){fprintf(stderr,"FAIL line %d\n",__LINE__);return 1;}}while(false)
int wmain(int argc,wchar_t** argv){
    using namespace rc;
    CHECK(argc==3);
    wcscpy_s(logPath,L"extra.log");
    HMODULE mod=LoadLibraryExW(argv[1],nullptr,LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR|LOAD_LIBRARY_SEARCH_SYSTEM32);
    CHECK(mod);
    auto p=GetProcAddress(mod,"SFSEPlugin_Version");
    const Descriptor* desc=nullptr;
    memcpy(&desc,&p,sizeof(desc));
    CHECK(desc && desc->version==expectedVersion && strcmp(desc->name,"ShowLocalTime")==0 && desc->minimum==sfse);
    CHECK(GetProcAddress(mod,"SFSEPlugin_Load"));
    CHECK(FreeLibrary(mod));
    puts("PASS packaged PE mapping, loaded descriptor, exports and unload; no SFSE entry call");
    U targets[4]{};
    if(wcscmp(argv[2],L"-")==0){
        // A full-length synthetic database must still fail the product hash check.
        std::vector<BYTE> invalid(5099968,0);
        FILE* file=nullptr;
        CHECK(!_wfopen_s(&file,L"invalid.fixture",L"wb"));
        CHECK(fwrite(invalid.data(),1,invalid.size(),file)==invalid.size());
        CHECK(!fclose(file) && !database(L"invalid.fixture",targets));
        puts("PASS invalid full-length database rejected (offline)");
        return 0;
    }
    CHECK(database(argv[2],targets));
    FILE* f=nullptr;CHECK(!_wfopen_s(&f,argv[2],L"rb"));
    std::vector<BYTE> data(5099968);
    CHECK(fread(data.data(),1,data.size(),f)==data.size());fclose(f);
    const wchar_t* test=L"db-control.fixture";
    CHECK(GetFileAttributesW(test)==INVALID_FILE_ATTRIBUTES);
    auto write=[&]() {
        FILE* out=nullptr;if(_wfopen_s(&out,test,L"wb"))return false;
        bool ok=fwrite(data.data(),1,data.size(),out)==data.size();
        return !fclose(out) && ok;
    };
    const U offsets[]={0,12,92,96+169746*4,96+169748*4,96+169749*4,96+169750*4};
    for(U offset:offsets){
        U old=read<U>(data.data(),offset);
        U wrong=offset==offsets[3]?0:old+1;
        memcpy(data.data()+offset,&wrong,sizeof wrong);
        CHECK(write() && !database(test,targets));
        memcpy(data.data()+offset,&old,sizeof old);
    }
    CHECK(write() && database(test,targets));
    HANDLE lock=CreateFileW(test,GENERIC_READ,0,nullptr,OPEN_EXISTING,FILE_ATTRIBUTE_NORMAL,nullptr);
    CHECK(lock!=INVALID_HANDLE_VALUE && !database(test,targets));CloseHandle(lock);
    CHECK(database(test,targets));
    CHECK(!resolve(test)); // current executable is deliberately not Starfield
    puts("PASS wrong format/build/count, missing/repointed entries, locked file, recovery and foreign executable rejection");
    return 0;
}
