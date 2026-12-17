{
    require(testAttribute(Qt::WA_DontShowOnScreen) && QApplication::platformName()=="offscreen"
        && QDir(sample).exists(".qa-miniaturas"),"Se requiere la carpeta privada de miniaturas");
    const bool formats=QDir(sample).exists(".formats");
    const bool small=QDir(sample).exists(".small");
    QJsonObject states;
    auto digest=[](const QPixmap &pix){
        const auto rgb=pix.toImage().convertToFormat(QImage::Format_RGB888);
        require(!rgb.isNull(),"Imagen vacía");
        QCryptographicHash hash(QCryptographicHash::Sha256);
        for(int y=0;y<rgb.height();++y)
            hash.addData(QByteArray::fromRawData(reinterpret_cast<const char*>(rgb.constScanLine(y)),rgb.width()*3));
        return QJsonArray{rgb.width(),rgb.height(),QString::fromLatin1(hash.result().toHex()),
                          rgb.pixelColor(rgb.width()/2,rgb.height()/2).name()};
    };
    auto inspect=[&](QString key){
        settle();settle();
        thumbnails.waitForDone();
        QCoreApplication::sendPostedEvents(this,QEvent::MetaCall);
        settle();
        QJsonObject frames;
        for(int i=0;i<files->count();++i){
            auto *item=files->item(i);
            const auto name=QFileInfo(item->data(Qt::UserRole).toString()).fileName();
            const auto tile=item->icon();
            auto sizes=tile.availableSizes();
            require(!name.isEmpty() && !sizes.isEmpty(),"Sin nombre o icono");
            auto plane=item->data(Qt::UserRole+1).value<QPixmap>();
            frames[name]=QJsonObject{{"source",plane.isNull()?QJsonArray{}:digest(plane)},{"icon",digest(tile.pixmap(sizes.last()))}};
        }
        auto crop=files->viewport()->grab();
        states[key]=QJsonObject{{"size",thumbSize->value()},{"frames",frames},{"strip",digest(crop)}};
    };
    tabs->setCurrentIndex(1);
    left->setCurrentIndex(0);
    thumbSize->setValue(small?72:132);
    browseDirectory(QDir(sample).absoluteFilePath("Serie"));
    require(files->count()==(formats?8:5),"Número de controles incorrecto");
    inspect("first");
    for(int size:{72,220,161,132}){
        thumbSize->setValue(size);
        inspect(QString::number(size));
    }
    browseDirectory(QDir(sample).absoluteFilePath("Vacia"));
    settle();
    browseDirectory(QDir(sample).absoluteFilePath("Serie"));
    inspect("return");
    globalOptions();
    auto *manual=preferencesDialog->findChild<QCheckBox*>("manualMonitor");
    auto *line=preferencesDialog->findChild<QLineEdit*>("monitor");
    require(manual && line,"Falta el selector de perfil");
    for(const auto &label:QStringList{"prophoto","srgb","auto"}){
        const auto file=QDir(sample).filePath(label+".icc");
        if(label=="auto")manual->setChecked(false);
        else{
            line->setText(file);
            if(manual->isChecked())emit line->editingFinished();
            else manual->setChecked(true);
            require(text(active_monitor())==file,"El perfil manual no quedó activo");
        }
        inspect(label);
        if(label=="prophoto"){
            thumbSize->setValue(220);
            inspect("prophoto220");
            thumbSize->setValue(132);
        }
    }
    preferencesDialog->hide();
    QFile report(dir.filePath("rust.json"));
    require(report.open(QIODevice::WriteOnly|QIODevice::NewOnly),"Salida reutilizada");
    report.write(QJsonDocument(states).toJson());
    return;
}
