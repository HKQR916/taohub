// TaoHub's standalone, per-playback adapter to MythTV FreeMHEG (GPL-2.0-or-later).
// Input and output are bounded JSON lines. Broadcast objects remain in memory.
#include "Engine.h"
#include "dsmcc.h"
#include <QGuiApplication>
#include <QPainter>
#include <QFontMetrics>
#include <QJsonDocument>
#include <QJsonObject>
#include <QJsonArray>
#include <QBuffer>
#include <QSocketNotifier>
#include <QTimer>
#include <QElapsedTimer>
#include <QProcess>
#include <QDir>
#include <memory>
#include <unistd.h>
#include <fcntl.h>
#include <sys/resource.h>

static QColor colour(MHRgba c) { return {c.red(), c.green(), c.blue(), c.alpha()}; }
static QSize bounded(int w, int h) { return {qBound(1,w,1920),qBound(1,h,1080)}; }
static void emitJson(const QJsonObject &value) {
    const auto bytes=QJsonDocument(value).toJson(QJsonDocument::Compact)+'\n';
    std::fwrite(bytes.data(),1,bytes.size(),stdout); std::fflush(stdout);
}
class Receiver;

class Text final : public MHTextDisplay {
    Receiver &owner; QImage image; QSize size{1,1}; QFont font{"Noto Sans CJK TC"};
public:
    explicit Text(Receiver &r):owner(r) {}
    void Draw(int x,int y) override;
    void SetSize(int w,int h) override { size=bounded(w,h); }
    void SetFont(int n,bool bold,bool italic) override { font.setPixelSize(qBound(1,n,256));font.setBold(bold);font.setItalic(italic); }
    QRect GetBounds(const QString &s,int &length,int maximum=-1) override {
        QFontMetrics fm(font);length=qBound(0,length,int(s.size()));
        if(maximum>=0) while(length>0 && fm.horizontalAdvance(s.left(length))>maximum) --length;
        return {0,-fm.ascent(),fm.horizontalAdvance(s.left(length)),fm.height()};
    }
    void Clear() override { image=QImage(size,QImage::Format_ARGB32_Premultiplied);image.fill(Qt::transparent); }
    void AddText(int x,int y,const QString &s,MHRgba c) override { if(image.isNull())Clear(); QPainter p(&image);p.setFont(font);p.setPen(colour(c));p.drawText(x,y,s); }
};

class Bitmap final : public MHBitmapDisplay {
    Receiver &owner; QImage image;
    void decode(const unsigned char *data,int length) { image=QImage::fromData(data,length);if(image.width()>1920||image.height()>1080)image=image.scaled(1920,1080,Qt::KeepAspectRatio); }
public:
    explicit Bitmap(Receiver &r):owner(r) {}
    void Draw(int x,int y,QRect rect,bool tiled,bool under) override;
    void CreateFromPNG(const unsigned char *d,int n) override { decode(d,n); }
    void CreateFromJPEG(const unsigned char *d,int n) override { decode(d,n); }
    void CreateFromMPEG(const unsigned char *d,int n) override {
        QProcess proc; proc.start(qEnvironmentVariable("FFMPEG","ffmpeg"),{"-v","error","-f","mpegvideo","-i","pipe:0","-frames:v","1","-f","image2pipe","-vcodec","png","pipe:1"});
        if(proc.waitForStarted(1000)){proc.write(reinterpret_cast<const char*>(d),n);proc.closeWriteChannel();if(proc.waitForFinished(3000))image=QImage::fromData(proc.readAllStandardOutput());else{proc.kill();proc.waitForFinished();}}
    }
    void ScaleImage(int w,int h) override { image=image.scaled(bounded(w,h)); }
    QSize GetSize() override { return image.size(); }
    bool IsOpaque() override { return !image.hasAlphaChannel(); }
};

class LineArt final : public MHDLADisplay {
    Receiver &owner;QImage image{1,1,QImage::Format_ARGB32_Premultiplied};
    QColor line,fill; int lineWidth=1;
    template<class F> void paint(F f){QPainter p(&image);p.setPen(QPen(line,lineWidth));p.setBrush(fill);f(p);}
public:
    LineArt(Receiver &r,MHRgba l,MHRgba f):owner(r),line(colour(l)),fill(colour(f)){Clear();}
    void Draw(int x,int y) override;
    void SetSize(int w,int h) override { image=QImage(bounded(w,h),QImage::Format_ARGB32_Premultiplied);Clear(); }
    void SetLineSize(int w) override { lineWidth=qBound(0,w,256); }
    void SetLineColour(MHRgba c) override { line=colour(c); }
    void SetFillColour(MHRgba c) override { fill=colour(c); }
    void Clear() override {image.fill(fill);}
    void DrawLine(int x,int y,int x2,int y2) override {paint([&](QPainter&p){p.drawLine(x,y,x2,y2);});}
    void DrawBorderedRectangle(int x,int y,int w,int h) override {paint([&](QPainter&p){p.drawRect(x,y,w,h);});}
    void DrawOval(int x,int y,int w,int h) override {paint([&](QPainter&p){p.drawEllipse(x,y,w,h);});}
    void DrawArcSector(int x,int y,int w,int h,int start,int arc,bool sector) override {paint([&](QPainter&p){if(sector)p.drawPie(x,y,w,h,start*16,arc*16);else p.drawArc(x,y,w,h,start*16,arc*16);});}
    void DrawPoly(bool filled,const MHPointVec &xs,const MHPointVec &ys) override {
        if(xs.size()!=ys.size()||xs.size()>4096)return;
        QPolygon points;for(size_t i=0;i<xs.size();++i)points<<QPoint(xs[i],ys[i]);
        paint([&](QPainter&p){if(filled)p.drawPolygon(points);else p.drawPolyline(points);});
    }
};

class Receiver final : public MHContext {
public:
    Dsmcc carousel;std::unique_ptr<MHEngine> engine;QImage image{720,576,QImage::Format_ARGB32_Premultiplied};
    QRegion dirty;QRect video{0,0,720,576};bool videoVisible=true,booted=false;
    int inputRegister=0,serviceId=1,networkId=0,transportId=0;quint64 sections=0,sequence=0;
    QElapsedTimer budget;QByteArray lastFrame;QStringList pendingKeys;
    Receiver() {image.fill(Qt::transparent);engine.reset(static_cast<MHEngine*>(MHCreateEngine(this)));}
    bool object(const QString &path,QByteArray &result) {
        QString safe=path;if(safe.startsWith("~//"))safe.remove(0,3);
        if(safe.contains(":")||safe.contains(QChar::Null)||safe.split('/').contains("..")||safe.size()>1024)return false;
        auto parts=safe.split('/',Qt::SkipEmptyParts);return carousel.GetDSMCCObject(parts,result)==0;
    }
    bool CheckCarouselObject(const QString &path) override {QByteArray bytes;return object(path,bytes);}
    bool GetCarouselData(const QString &path,QByteArray &bytes) override {return object(path,bytes);}
    void SetInputRegister(int n) override {inputRegister=n;}
    void RequireRedraw(const QRegion &r) override {dirty|=r;}
    MHDLADisplay *CreateDynamicLineArt(bool,MHRgba l,MHRgba f) override {return new LineArt(*this,l,f);}
    MHTextDisplay *CreateText() override {return new Text(*this);}
    MHBitmapDisplay *CreateBitmap(bool) override {return new Bitmap(*this);}
    void DrawRect(int x,int y,int w,int h,MHRgba c) override {QPainter p(&image);p.fillRect(x,y,w,h,colour(c));}
    void DrawVideo(const QRect&,const QRect &display) override {
        video=display;QPainter p(&image);p.setCompositionMode(QPainter::CompositionMode_Source);p.fillRect(display,Qt::transparent);
    }
    void DrawBackground(const QRegion&) override {} // The browser's live video is beneath the transparent plane.
    int GetChannelIndex(const QString &path) override {
        if(path=="rec://svc/def"||path=="rec://svc/cur")return serviceId;
        if(path.startsWith("dvb://")) {bool ok=false;int sid=path.section('.',-1).toInt(&ok,16);if(ok&&sid==serviceId)return sid;}
        return -1;
    }
    bool GetServiceInfo(int id,int &net,int &orig,int &ts,int &sid) override {if(id!=serviceId)return false;net=orig=networkId;ts=transportId;sid=serviceId;return true;}
    bool TuneTo(int id,int) override {return id==serviceId;}
    bool CheckStop() override {return budget.isValid() && budget.elapsed()>200;}
    bool BeginStream(const QString &s,MHStream *notify=nullptr) override {if(GetChannelIndex(s)<0)return false;if(notify)engine->StreamStarted(notify,true);return true;}
    void EndStream() override {}
    bool BeginAudio(int) override {return true;}
    void StopAudio() override {}
    bool BeginVideo(int) override {videoVisible=true;return true;}
    void StopVideo() override {videoVisible=false;}
    std::chrono::milliseconds GetStreamPos() override {return -1ms;}
    std::chrono::milliseconds GetStreamMaxPos() override {return -1ms;}
    std::chrono::milliseconds SetStreamPos(std::chrono::milliseconds) override {return -1ms;}
    void StreamPlay(bool) override {}
    const char *GetReceiverId() override {return "TaoHub";}
    const char *GetDSMCCId() override {return "DSMCC";}
    int GetICStatus() override {return 2;}
    void drawImage(int x,int y,const QImage &source) {QPainter p(&image);p.drawImage(x,y,source);}
    void tick() {
        budget.restart();try {engine->RunAll();}catch(...){emitJson({{"type","mhegError"},{"message","The broadcast application could not be executed."}});return;}
        if(engine->HasScene()) {
            const QSize size=engine->SceneSize();
            if(size.width()>0&&size.height()>0&&size.width()<=1920&&size.height()<=1080&&size!=image.size()){
                image=QImage(size,QImage::Format_ARGB32_Premultiplied);image.fill(Qt::transparent);video=image.rect();dirty|=image.rect();
            }
        }
        bool now=engine->HasScene();
        if(!now)return;
        if(!booted){booted=true;dirty|=image.rect();emitJson({{"type","mhegStatus"},{"loaded",true},{"sections",double(sections)}});}
        if(dirty.isEmpty())return;
        dirty=QRegion();image.fill(Qt::transparent);video=videoVisible?image.rect():QRect();engine->DrawDisplay(QRegion(image.rect()));
        QByteArray png;QBuffer buffer(&png);buffer.open(QIODevice::WriteOnly);image.save(&buffer,"PNG");
        QByteArray identity=png+QByteArray::number(video.x())+","+QByteArray::number(video.y())+","+QByteArray::number(video.width())+","+QByteArray::number(video.height());
        if(identity==lastFrame)return;lastFrame=identity;
        emitJson({{"type","mhegFrame"},{"sequence",double(++sequence)},{"png",QString::fromLatin1(png.toBase64())},
            {"width",image.width()},{"height",image.height()},{"videoRect",QJsonObject{{"left",double(video.x())/image.width()},{"top",double(video.y())/image.height()},{"width",double(video.width())/image.width()},{"height",double(video.height())/image.height()}}}});
    }
    void message(const QJsonObject &m) {
        auto type=m.value("type").toString();
        if(type=="section") {
            QByteArray bytes=QByteArray::fromBase64(m.value("data").toString().toLatin1());
            if(bytes.size()<24||bytes.size()>4096||uint8_t(bytes[0])<0x3b||uint8_t(bytes[0])>0x3d)return;
            carousel.ProcessSection(reinterpret_cast<const unsigned char*>(bytes.data()),bytes.size(),m.value("componentTag").toInt(),unsigned(m.value("carouselId").toDouble()),0x0106);++sections;
        } else if(type=="service") {int sid=m.value("serviceId").toInt(1);if(sid!=serviceId)engine->SetBooting();serviceId=sid;networkId=m.value("networkId").toInt();transportId=m.value("transportId").toInt();}
        else if(type=="key") {
            const int key=m.value("key").toInt(-1);
            if(key>=1&&key<=104){engine->GenerateUserAction(key);dirty|=image.rect();}
        } else if(type=="inspect") {QByteArray bytes;bool ok=object(m.value("path").toString(),bytes);emitJson({{"type","object"},{"path",m.value("path")},{"found",ok},{"data",QString::fromLatin1(bytes.toBase64())}});}
    }
};
void Text::Draw(int x,int y){owner.drawImage(x,y,image);}
void LineArt::Draw(int x,int y){owner.drawImage(x,y,image);}
void Bitmap::Draw(int x,int y,QRect rect,bool tiled,bool) {
    QPainter p(&owner.image);p.setClipRect(rect);
    if(tiled)p.fillRect(rect,QBrush(image));else p.drawImage(x,y,image);
}

int main(int argc,char **argv) {
    qputenv("QT_QPA_PLATFORM","offscreen");
    struct rlimit memory{768*1024*1024,768*1024*1024};setrlimit(RLIMIT_AS,&memory);
    QGuiApplication app(argc,argv);QLocale::setDefault(QLocale(QLocale::Chinese,QLocale::HongKong));
    MHSetLogging(stderr,MHLogError|MHLogWarning);
    Receiver receiver;QByteArray input;
    fcntl(STDIN_FILENO,F_SETFL,fcntl(STDIN_FILENO,F_GETFL)|O_NONBLOCK);
    QSocketNotifier notifier(STDIN_FILENO,QSocketNotifier::Read);
    QObject::connect(&notifier,&QSocketNotifier::activated,[&]{
        char data[65536];ssize_t n=read(STDIN_FILENO,data,sizeof(data));
        if(n==0){app.quit();return;}if(n<0)return;input.append(data,n);
        if(input.size()>1024*1024){app.exit(2);return;}
        int end=0;while((end=input.indexOf('\n'))>=0){const auto value=QJsonDocument::fromJson(input.left(end));input.remove(0,end+1);if(!value.isObject()){app.exit(2);return;}receiver.message(value.object());}
    });
    QTimer timer;QObject::connect(&timer,&QTimer::timeout,[&]{receiver.tick();});timer.start(50);
    emitJson({{"type","mhegReady"}});return app.exec();
}
