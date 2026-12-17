// No network work at startup. Only the explicit Help action reaches GitHub.
namespace distribution {
const QString repository="alejandro-probatia/ProbRAW";
const QString current="0.4.4";

static QStringList types(){
#if defined(Q_OS_WIN)
    return {".exe",".msi",".zip"};
#elif defined(Q_OS_MACOS)
    return {".dmg",".pkg",".zip"};
#else
    return {".deb",".pkg.tar.zst",".pkg.tar.xz",".pkg.tar",".rpm",".appimage"};
#endif
}
static bool valid(const QJsonObject &asset){
    auto name=asset["name"].toString();
    static const QRegularExpression safe(R"(^[a-zA-Z0-9][a-zA-Z0-9 _+().-]{0,200}$)");
    auto url=QUrl(asset["browser_download_url"].toString(),QUrl::StrictMode);
    return safe.match(name).hasMatch() && !name.contains("..") && !name.endsWith(" ") && !name.endsWith(".")
        && url.isValid() && url.scheme()=="https" && url.host()=="github.com"
        && url.userInfo().isEmpty() && url.port()==-1 && url.path().startsWith("/"+repository+"/releases/download/")
        && !url.path().contains("/../") && !url.path().contains('\\') && url.fileName()==name;
}
static QJsonObject selectAsset(const QJsonArray &assets){
    for(const auto &ext:types())for(auto item:assets){
        auto asset=item.toObject();
        auto name=asset["name"].toString().toLower();
        if(!valid(asset) || !name.endsWith(ext))continue;
#ifdef Q_OS_WIN
        if(ext==".zip" && !(name.contains("win") || name.contains("portable")))continue;
#elif defined(Q_OS_MACOS)
        if(ext==".zip" && !(name.contains("mac") || name.contains("darwin")||name.contains("osx")))continue;
#endif
        return asset;
    }
    return {};
}
static QString sha(QString raw){
    raw=raw.trimmed().toLower();
    if(raw.startsWith("sha256:"))raw=raw.mid(7);
    static const QRegularExpression hex("^[0-9a-f]{64}$");
    return hex.match(raw).hasMatch()?raw:QString();
}
static bool get(QWidget *parent,QNetworkAccessManager &network,const QUrl &url,QIODevice &dest,qint64 max){
    QNetworkRequest req(url);
    req.setRawHeader("User-Agent","ProbRAW-Desktop/0.4.4");
    req.setTransferTimeout(30000);
    req.setAttribute(QNetworkRequest::RedirectPolicyAttribute,QNetworkRequest::NoLessSafeRedirectPolicy);
    auto *reply=network.get(req);
    QProgressDialog progress("Consultando "+url.host()+"…","Cancelar",0,0,parent);
    progress.setWindowModality(Qt::WindowModal);
    progress.setAutoClose(false);
    QEventLoop event;
    QObject::connect(reply,&QNetworkReply::finished,&event,&QEventLoop::quit);
    QObject::connect(&progress,&QProgressDialog::canceled,reply,&QNetworkReply::abort);
    qint64 total=0;
    bool valid=true;
    auto consume=[&]{
        auto buffer=reply->readAll();
        total+=buffer.size();
        if(total>max || dest.write(buffer)!=buffer.size()){
            valid=false;
            if(reply->isRunning())reply->abort();
        }
    };
    QObject::connect(reply,&QNetworkReply::readyRead,&event,consume);
    QObject::connect(reply,&QNetworkReply::downloadProgress,&event,[&](qint64 n,qint64 size){
        if(size>0){progress.setMaximum(1000);progress.setValue(int(n*1000/size));}
    });
    if(!reply->isFinished())event.exec();
    if(reply->bytesAvailable())consume();
    const bool ok=valid && !progress.wasCanceled() && reply->error()==QNetworkReply::NoError &&
        reply->attribute(QNetworkRequest::HttpStatusCodeAttribute).toInt()==200;
    progress.close();
    if(!ok && reply->error()!=QNetworkReply::OperationCanceledError)
        QMessageBox::warning(parent,"Actualizaciones","Descarga fallida · "+reply->errorString());
    if(!valid)QMessageBox::warning(parent,"Actualizaciones","No se pudo guardar la descarga o superó el límite previsto.");
    delete reply;
    return ok;
}
static QJsonObject latest(QWidget *parent){
    QNetworkAccessManager network;
    QBuffer info;info.open(QIODevice::WriteOnly);
    const QUrl endpoint("https://api.github.com/repos/"+repository+"/releases/latest");
    if(!get(parent,network,endpoint,info,4*1024*1024))return {};
    auto release=QJsonDocument::fromJson(info.data()).object();
    auto version=release["tag_name"].toString();
    if(version.startsWith('v'))version.remove(0,1);
    auto remote=QVersionNumber::fromString(version);
    require(!remote.isNull() && !release["draft"].toBool() && !release["prerelease"].toBool(),"Publicación no válida");
    return release;
}

static void check(QWidget *parent,QJsonObject release={}){
    if(release.isEmpty())release=latest(parent);
    if(release.isEmpty())return;
    QNetworkAccessManager network;
    auto version=release["tag_name"].toString();
    if(version.startsWith('v'))version.remove(0,1);
    auto remote=QVersionNumber::fromString(version);
    auto message=QString("ProbRAW instalado · %1\nÚltima versión · %2").arg(current,version);
    auto list=release["assets"].toArray();
    auto file=selectAsset(list);
    auto name=file["name"].toString();
    auto size=file["size"].toInteger();
    auto digest=sha(file["digest"].toString());
    QUrl sidecar;
    for(auto a:list)if(valid(a.toObject()) && a.toObject()["name"].toString()==name+".sha256")
        sidecar=QUrl(a.toObject()["browser_download_url"].toString());
    if(!file.isEmpty())message+=QString("\n%1 · %2\nSHA-256 · %3")
        .arg(name,QLocale().formattedDataSize(size),!digest.isEmpty()||!sidecar.isEmpty()?"disponible":"no publicado");
    if(remote<=QVersionNumber::fromString(current) || file.isEmpty()){
        message+=remote<=QVersionNumber::fromString(current)?"\nLa aplicación está al día.":"\nSin instalador para este sistema.";
        QMessageBox::information(parent,"Actualizaciones",message);
        return;
    }
    if(QMessageBox::question(parent,"Actualizaciones",message+"\n¿Descargar este archivo?",QMessageBox::Yes|QMessageBox::No,QMessageBox::No)!=QMessageBox::Yes)return;
    if(digest.isEmpty() && !sidecar.isEmpty()){
        QBuffer checksum;checksum.open(QIODevice::WriteOnly);
        if(!get(parent,network,sidecar,checksum,8192))return;
        digest=sha(QString::fromUtf8(checksum.data()).simplified().section(' ',0,0));
        require(!digest.isEmpty(),"Checksum SHA-256 inválido");
    }
    require(size>0 && size<=qint64(4)*1024*1024*1024,"Tamaño de descarga no válido");
    auto downloads=QStandardPaths::writableLocation(QStandardPaths::DownloadLocation);
    require(!downloads.isEmpty() && QDir::isAbsolutePath(downloads),"Carpeta de descargas no disponible");
    auto dir=QDir(downloads).filePath("ProbRAW updates");
    require(!QFileInfo(dir).isSymLink() && QDir().mkpath(dir),"Carpeta de descargas no disponible");
    auto output=QDir(dir).filePath(name);
    require(!QFileInfo::exists(output) && !QFileInfo(output).isSymLink(),"Ya existe un archivo con ese nombre");
    QTemporaryFile staging(QDir(dir).filePath(".probraw-XXXXXX"));
    require(staging.open(),"No se pudo preparar la descarga");
    if(!get(parent,network,QUrl(file["browser_download_url"].toString()),staging,size))return;
    require(staging.size()==size && staging.seek(0),"Descarga incompleta");
    QCryptographicHash hash(QCryptographicHash::Sha256);
    require(hash.addData(&staging),"No se pudo leer la descarga");
    require((digest.isEmpty() && file["digest"].toString().isEmpty()) || digest==QString::fromLatin1(hash.result().toHex()),"Hash SHA-256 incorrecto");
    staging.close();
    require(staging.rename(output),"No se pudo publicar el archivo en Descargas");
    staging.setAutoRemove(false);
    if(digest.isEmpty()){
        QMessageBox::information(parent,"Actualizaciones","Descarga sin SHA-256 publicado. Compruebe el archivo manualmente.\n"+output);
        return;
    }
    if(QMessageBox::question(parent,"Actualizaciones","SHA-256 comprobado. Guarde su trabajo.\n¿Abrir el instalador?\n"+output,QMessageBox::Yes|QMessageBox::No,QMessageBox::No)==QMessageBox::Yes)
        require(QDesktopServices::openUrl(QUrl::fromLocalFile(output)),"Abra el instalador desde Descargas");
}

static void about(QWidget *parent,QJsonObject &cached) {
    QDialog dialog(parent);
    dialog.setWindowTitle("Acerca de ProbRAW");
    dialog.setModal(true);
    dialog.resize(640,360);
    auto *layout=new QVBoxLayout(&dialog);
    layout->setContentsMargins(12,12,12,12);
    layout->setSpacing(10);
    auto *title=new QLabel("ProbRAW");
    title->setStyleSheet("font-size: 22px; font-weight: 700;");
    layout->addWidget(title);
    auto note=[&](const QString &text){
        auto *label=new QLabel(text);
        label->setWordWrap(true);
        label->setStyleSheet("font-size: 12px; color: #d4d4d4;");
        layout->addWidget(label);
    };
    note("Revelado RAW tecnico, trazable y reproducible para entornos cientificos.");
    auto *grid=new QGridLayout;
    grid->setHorizontalSpacing(10);
    grid->setVerticalSpacing(6);
    auto row=[grid](int n,const QString &label,const QString &value,bool rich=false){
        auto *k=new QLabel(label);
        k->setStyleSheet("font-weight: 600; color: #f0f0f0;");
        auto *v=new QLabel(value);
        v->setTextFormat(rich?Qt::RichText:Qt::PlainText);
        v->setOpenExternalLinks(rich);
        v->setTextInteractionFlags(rich?Qt::TextBrowserInteraction:Qt::TextSelectableByMouse);
        v->setWordWrap(true);
        grid->addWidget(k,n,0);
        grid->addWidget(v,n,1);
        return v;
    };
    auto director=qEnvironmentVariable("PROBRAW_PROJECT_DIRECTOR").trimmed();
    if(director.isEmpty())director=qEnvironmentVariable("NEXORAW_PROJECT_DIRECTOR").trimmed();
    auto email=qEnvironmentVariable("PROBRAW_CONTACT_EMAIL").trimmed();
    if(email.isEmpty())email="alejandro.maestre@imagencientifica.es";
    row(0,"Entidades colaboradoras:","<a href=\"https://probatia.com\">PROBATIA</a> / <a href=\"https://imagencientifica.es\">AEICF</a>",true);
    row(1,"Direccion y desarrollo:",director.isEmpty()?"Alejandro Maestre Gasteazi":director);
    row(2,"Contacto:",QString("<a href=\"mailto:%1\">%1</a>").arg(email.toHtmlEscaped()),true);
    row(3,"Version en ejecucion:",current);
    row(4,"Backend:","LibRaw + ArgyllCMS");
    bool amaze=false;
    for(const auto &method:raw_methods())if(method.available && text(method.id)=="amaze")amaze=true;
    row(5,"Soporte AMaZE:",amaze?"Activo":"No activo (LibRaw)");
    auto *status=row(6,"Estado de version:","Sin comprobar");
    layout->addLayout(grid);
    note("La comprobacion usa GitHub Releases. El asistente de actualizacion muestra el instalador, "
         "la verificacion SHA-256 y los pasos antes de abrirlo.");
    auto *buttons=new QHBoxLayout;
    auto *fetch=new QPushButton("Comprobar ultima version");
    auto *update=new QPushButton("Asistente de actualizacion");
    auto *web=new QPushButton("Abrir releases");
    auto *close=new QPushButton("Cerrar");
    buttons->addWidget(fetch);
    buttons->addWidget(update);
    buttons->addStretch(1);
    buttons->addWidget(web);
    buttons->addWidget(close);
    layout->addLayout(buttons);
    auto refresh=[&]{
        auto version=cached["tag_name"].toString();
        if(version.startsWith('v'))version.remove(0,1);
        bool newer=QVersionNumber::fromString(version)>QVersionNumber::fromString(current);
        status->setText(cached.isEmpty()?"Sin comprobar":newer
            ?QString("Actualizacion disponible: %1 (actual: %2)").arg(version,current)
            :"Estas en la ultima version: "+current);
        status->setStyleSheet("color: #f0f0f0;");
        update->setEnabled(newer&&!selectAsset(cached["assets"].toArray()).isEmpty());
    };
    QObject::connect(fetch,&QPushButton::clicked,&dialog,[&]{
        fetch->setEnabled(false);
        update->setEnabled(false);
        status->setText("Comprobando version mas reciente...");
        try {
            cached=latest(&dialog);
            refresh();
        } catch(const std::exception &e) {
            status->setText("No se pudo comprobar la version: "+QString::fromUtf8(e.what()));
            status->setStyleSheet("color: #f87171;");
        }
        fetch->setEnabled(true);
    });
    QObject::connect(update,&QPushButton::clicked,&dialog,[&]{
        try {check(&dialog,cached);}
        catch(const std::exception &e){QMessageBox::warning(&dialog,"Actualizaciones",QString::fromUtf8(e.what()));}
    });
    QObject::connect(web,&QPushButton::clicked,&dialog,[]{
        QDesktopServices::openUrl(QUrl("https://github.com/"+repository+"/releases"));
    });
    QObject::connect(close,&QPushButton::clicked,&dialog,&QDialog::accept);
    refresh();
    dialog.exec();
}
}
