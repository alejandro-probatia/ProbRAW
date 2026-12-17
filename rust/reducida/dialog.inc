// Instrumented copy only. Run with temporary copies, the offscreen backend and a private home.
{
    const QDir root(sample);
    require(root.exists(".qa-monitor") && root.exists(".escala") &&
        QApplication::platformName()=="offscreen" && testAttribute(Qt::WA_DontShowOnScreen),"Solo en el ensayo 1:1");
    if(root.exists(".sin_sello")){
        const QJsonObject local{{"C2PA_TIMESTAMP_URL","http://127.0.0.1:1/stamp"}};
        configure(QJsonDocument(local).toJson(QJsonDocument::Compact).toStdString(),"","");
    }
    QFile plan(root.filePath(".escala"));
    require(plan.open(QIODevice::ReadOnly),"Falta la secuencia");
    resize(1800,1020);
    activate(root.absolutePath(),false);
    setDirectory(root.filePath("01_ORG"),true);
    tabs->setCurrentIndex(1);
    right->setCurrentIndex(0);
    left->setCurrentIndex(0);
    auto wait=[&](int delay){
        QElapsedTimer watch;
        watch.start();
        do {
            QCoreApplication::processEvents();
            QThread::msleep(7);
        }while((watch.elapsed()<delay || !pending.isEmpty() || rendering || editor.decoding() ||
            sampling || previews.activeThreadCount() || thumbnails.activeThreadCount() || selectionDelay.isActive() || autosave.isActive() ||
            detailDelay.isActive() || progress.showingResult()) && watch.elapsed()<65000);
        require(watch.elapsed()<65000,"Se agotó la espera del visor");
    };
    overlay->setChecked(false); // Measure the photograph without clipping colours.
    const auto buttons=toolbar->findChildren<QToolButton*>();
    require(buttons.size()==14,"Falta la barra");
    auto click=[&](int i){
        auto *button=buttons.at(i);
        const auto point=button->rect().center();
        auto *target=childAt(button->mapTo(this,point));
        require(target==button && button->isEnabled(),"Pulsación inaccesible");
        int fired=0;
        auto link=connect(button,&QToolButton::clicked,this,[&]{++fired;});
        for(auto event:{QEvent::MouseButtonPress,QEvent::MouseButtonRelease}){
            QMouseEvent mouse(event,point,button->mapToGlobal(point),Qt::LeftButton,
                event==QEvent::MouseButtonRelease?Qt::NoButton:Qt::LeftButton,Qt::NoModifier);
            QApplication::sendEvent(target,&mouse);
        }
        disconnect(link);
        require(fired==1,"El botón no recibió la pulsación");
    };
    auto pixels=[](const QImage &img){
        auto data=img.convertToFormat(QImage::Format_RGB888);
        QCryptographicHash hash(QCryptographicHash::Sha256);
        for(int y=0;y<data.height();++y)
            hash.addData(QByteArray::fromRawData(reinterpret_cast<const char*>(data.constScanLine(y)),3*data.width()));
        return QString::fromLatin1(hash.result().toHex());
    };

    auto choose=[&](QString name){
        for(int i=0;i<files->count();++i){
            auto *item=files->item(i);
            if(QFileInfo(item->data(Qt::UserRole).toString()).fileName()!=name)continue;
            auto *port=files->viewport();
            const auto pos=files->visualItemRect(item).center();
            require(port->rect().contains(pos) && files->itemAt(pos)==item,"Miniatura inaccesible");
            const bool enabled=port->isEnabled();
            if(enabled){
                for(auto event:{QEvent::MouseButtonPress,QEvent::MouseButtonRelease}){
                    QMouseEvent mouse(event,pos,port->mapToGlobal(pos),Qt::LeftButton,
                        event==QEvent::MouseButtonRelease?Qt::NoButton:Qt::LeftButton,Qt::NoModifier);
                    QApplication::sendEvent(port,&mouse);
                }
            }
            return enabled;
        }
        throw std::runtime_error("Miniatura ausente");
    };
    auto selected=[&]()->QString{
        auto *item=files->currentItem();
        return item && item->isSelected()?QFileInfo(item->data(Qt::UserRole).toString()).fileName():QString{};
    };
    auto mark=[&](QString tag){
        QFile f(dir.filePath(tag));
        require(f.open(QIODevice::WriteOnly|QIODevice::NewOnly),"Marca repetida");
    };
    QJsonObject states;
    wait(450);
    if(root.exists(".precisa"))detail.precision->setChecked(true);
    if(root.exists(".cache")){
        const auto file=root.filePath("01_ORG/A.NEF");
        rust::Vec<rust::String> paths;
        paths.push_back(bytes(file));
        editor.cache_images(std::move(paths));
        require(!editor.finish_job(true).empty(),"No se preparó la caché");
    }
    for(const auto value:QJsonDocument::fromJson(plan.readAll()).array()){
        const auto step=value.toObject();
        const QString tag=step["label"].toString(),photo=step["photo"].toString(),nextPhoto=step["next"].toString();
        const bool opening=!photo.isEmpty();
        const auto key=viewer->result().cacheKey();
        const auto previousSamples=colorimetric.cacheKey();
        QElapsedTimer elapsed;
        QJsonObject result;
        mark(tag+"-start");
        elapsed.start();
        const auto op=step["action"].toString();
        if(opening){
            if(tag=="directa")openImage(root.filePath("01_ORG/"+photo));
            else require(choose(photo) && selected()==photo,"Falló la primera selección");
        }else if(op=="sharp")right->setCurrentIndex(2);
        else if(op=="ev")exposure->setValue(exposure->value()+.25);
        else if(op=="undo" || op=="redo"){
            auto *cmd=op=="undo"?undoAction:redoAction;
            require(cmd->isEnabled(),"Acción del historial desactivada");
            cmd->trigger();
        }else if(op=="export"){
            const auto path=dir.filePath(tag+".tiff");
            require(!QFileInfo::exists(path),"El derivado ya existía");
            editor.start_derivative(bytes(path),bytes(decode.compression->currentData().toString()),decode.workers->value());
            require(!editor.finish_export(true).empty() && QFileInfo::exists(path),"Falta el TIFF");
        }else click(step["button"].toInt());
        bool tried=false;
        qint64 last=0, gap=0, blocked=0, disabled=-1;
        while(true){
            QCoreApplication::processEvents();
            auto ms=elapsed.elapsed();
            gap=std::max(gap,ms-last);
            last=ms;
            if(!files->isEnabled()){
                if(disabled<0)disabled=ms;
            }else if(disabled>=0){
                blocked+=ms-disabled;
                disabled=-1;
            }
            if(!nextPhoto.isEmpty() && !tried && ms>=step["delay"].toInt()){
                tried=true;
                result["attempt"]=ms;
                result["loading"]=editor.decoding() || !pending.isEmpty();
                result["guarded"]=!menuBar()->isEnabled() && !viewer->isEnabled();
                result["enabled"]=choose(nextPhoto);
                result["selected"]=selected();
                if(step.contains("last")){
                    result["third_enabled"]=choose(step["last"].toString());
                    result["third"]=selected();
                }
            }
            if(!viewer->provisional.isNull()){
                require((tag=="directa" || selected()==photo) && !replacingStrip,"Provisional de otra selección");
                require(key==viewer->result().cacheKey() && previousSamples==colorimetric.cacheKey(),
                    "El JPEG pasó a los datos de análisis");
                if(!result.contains("first")){
                    const auto display=viewer->viewport()->grab();
                    require(!display.isNull() && !viewer->isEnabled() && !menuBar()->isEnabled(),"Provisional sin protección");
                    result["first"]=elapsed.elapsed();
                    result["first_file"]=QFileInfo(pending).fileName();
                    result["provisional"]=pixels(viewer->provisional);
                    result["preview_image"]=QJsonArray{viewer->provisional.width(),viewer->provisional.height()};
                    result["guarded_first"]=!viewer->isEnabled() && !menuBar()->isEnabled();
                }
            }
            bool changed=key!=viewer->result().cacheKey();
            if(changed && !result.contains("first") && !viewer->result().isNull()){
                const auto displayed=viewer->viewport()->grab();
                require(!displayed.isNull(),"Sin imagen presentada");
                result["first"]=elapsed.elapsed();
                result["first_file"]=QFileInfo(current).fileName();
            }
            if((nextPhoto.isEmpty() || tried) && !selectionDelay.isActive() && pending.isEmpty()
                    && loaded && !editor.decoding() && !rendering && !initialFrame
                    && (changed || !opening) && !viewer->result().isNull()){
                if(!changed)require(!viewer->viewport()->grab().isNull(),"Vista vacía");
                result["ready"]=elapsed.elapsed();
                break;
            }
            require(ms<90000,"Tiempo agotado al cargar");
            QThread::msleep(8);
        }
        result["gap"]=gap;
        result["disabled"]=blocked;
        mark(tag+"-end");
        wait(550);
        result["overview"]=editor.is_overview();
        result["cache"]=editor.preview_cached();
        result["undo"]=editor.can_undo(false);
        result["redo"]=editor.can_undo(true);
        result["exposure"]=exposure->value();
        result["promoting"]=refiningSource || paintingSource;
        if(tag=="comparar"){
            require(compare->isChecked() && before->isVisible() && !before->result().isNull(),"Antes no se presentó");
            result["before_image"]=QJsonArray{before->result().width(),before->result().height()};
            result["before"]=pixels(before->result());
        }
        if(tag=="nitidez")require(right->currentIndex()==2 && detail.image==QSize(8288,5520),"Nitidez reducida");
        if(step["pick"].toBool()){
            require(viewer->tool==9 && viewer->isEnabled(),"Cuentagotas desactivado");
            auto *port=viewer->viewport();
            const auto point=port->rect().center();
            for(auto type:{QEvent::MouseButtonPress,QEvent::MouseButtonRelease}){
                QMouseEvent mouse(type,point,port->mapToGlobal(point),Qt::LeftButton,
                    type==QEvent::MouseButtonPress?Qt::LeftButton:Qt::NoButton,Qt::NoModifier);
                QApplication::sendEvent(port,&mouse);
            }
            wait(700);
            const auto rows=sampleModel["data"].toObject()["samples"].toArray();
            require(rows.size()==1,"Falta la lectura de la muestra");
            const auto row=rows.first().toObject();
            result["reading"]=row["reading_status"];
            result["sample_size"]=row["image_size"];
        }
        result["photo"]=QFileInfo(current).fileName();
        result["strip"]=selected();
        result["srgb"]=pixels(colorimetric);
        result["rgb"]=pixels(viewer->result());
        result["image"]=QJsonArray{viewer->result().width(),viewer->result().height()};
        result["scale"]=viewer->scaleFactor();
        result["enabled_end"]=centralWidget()->isEnabled() && files->isEnabled() &&
            viewer->isEnabled() && menuBar()->isEnabled() && right->isEnabled() && left->isEnabled();
        result["idle"]=!editor.selecting() && !editor.decoding() && pending.isEmpty() && !rendering && !selectionDelay.isActive();
        result["marked"]=QFileInfo(selection->toolTip()).fileName();
        require(viewer->provisional.isNull(),"JPEG después de finalizar");
        for(int i=0;i<files->count();++i){
            auto *item=files->item(i);
            if(!item->data(Qt::UserRole).toString().endsWith(".NEF",Qt::CaseInsensitive))continue;
            const auto tile=item->data(Qt::UserRole+1).value<QPixmap>().toImage();
            if(!tile.isNull()){
                result["tile"]=pixels(tile);
                result["tile_image"]=QJsonArray{tile.width(),tile.height()};
            }
        }
        states[tag]=result;
    }
    QFile file(dir.filePath("rust.json"));
    require(file.open(QIODevice::WriteOnly|QIODevice::NewOnly),"Registro repetido");
    file.write(QJsonDocument(states).toJson());
    return;
}
