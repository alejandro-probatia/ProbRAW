{
    require(QDir(sample).exists(".qa-tira") && testAttribute(Qt::WA_DontShowOnScreen)
        && QApplication::platformName()=="offscreen","Solo ensayo privado de miniaturas");
    QJsonObject states;
    tabs->setCurrentIndex(1);
    left->setCurrentIndex(0);
    settle();
    auto openFolder=[&](QString name){
        browseDirectory(QDir(sample).absoluteFilePath(name));
        require(QFileInfo(folder->toolTip()).fileName()==name,"Carpeta no activa");
    };
    auto names=[&]{
        QJsonArray list;
        for(int i=0;i<files->count();++i) {
            auto *item=files->item(i);
            const auto name=QFileInfo(item->data(Qt::UserRole).toString()).fileName();
            if(name.isEmpty())list.append(item->text());
            else {
                require(item->flags().testFlag(Qt::ItemIsSelectable)&&name==item->data(Qt::AccessibleTextRole).toString(),"Nombre inaccesible");
                list.append(name);
            }
        }
        return list;
    };
    auto collect=[&]{
        for(int i=0;i<10;++i){
            thumbnails.waitForDone();
            QCoreApplication::sendPostedEvents(this,QEvent::MetaCall);
            if(!thumbnails.activeThreadCount())break;
        }
    };
    auto colors=[&]{
        QJsonObject values;
        for(int i=0;i<files->count();++i) {
            auto *p=files->item(i);
            auto image=p->data(Qt::UserRole+1).value<QPixmap>().toImage();
            if(!image.isNull())values[QFileInfo(p->data(Qt::UserRole).toString()).fileName()]=image.pixelColor(image.width()/2,image.height()/2).name();
        }
        return values;
    };
    // Complete decoding before the event loop receives the notification.
    // Removing the first file must not transfer its pixels to the next one.
    openFolder("Cambio");
    require(files->count()==3,"Carpeta con tres controles");
    for(int i=0;i<3;++i)thumbnail(i,files->item(i)->data(Qt::UserRole).toString());
    thumbnails.waitForDone();
    auto absent=files->item(0)->data(Qt::UserRole).toString();
    require(QFileInfo(absent).fileName()=="A.tiff" && QFile::remove(absent),"Baja de prueba");
    emit files->itemActivated(files->item(0));
    states["remaining"]=names();
    collect();
    states["colors"]=colors();
    for(int n:{0,499,500,501,533}){
        QElapsedTimer clock;clock.start();
        openFolder(QString::number(n));
        QJsonObject test;
        test["ms"]=clock.elapsed();
        test["items"]=names();
        states[QString::number(n)]=test;
    }
    settle();settle();
    collect();
    auto inspect=[&](QString key){
        QJsonObject test;
        auto imgs=colors();
        test["residents"]=imgs.size();
        test["total"]=files->count();
        test["slider"]=thumbSize->value();
        test["scroll"]=files->horizontalScrollBar()->value();
        test["maximum"]=files->horizontalScrollBar()->maximum();
        QJsonObject visible;
        for(int i=0;i<files->count();++i){
            auto *p=files->item(i);
            auto path=QFileInfo(p->data(Qt::UserRole).toString()).fileName();
            auto area=files->visualItemRect(p);
            if(!path.isEmpty()&&files->viewport()->rect().intersects(area))
                visible[path]=imgs.value(path).toString();
        }
        test["visible"]=visible;
        states[key]=test;
    };
    auto wait=[&]{settle();settle();settle();collect();settle();};
    inspect("first");
    files->scrollToBottom();
    files->horizontalScrollBar()->setValue(files->horizontalScrollBar()->maximum());
    wait();
    inspect("end");
    thumbSize->setValue(220);wait();inspect("wide");
    thumbSize->setValue(72);wait();inspect("narrow");
    auto *last=files->item(files->count()-1);
    if(last->flags().testFlag(Qt::ItemIsSelectable)){
        files->setFocus();
        files->setCurrentItem(last,QItemSelectionModel::ClearAndSelect);
        files->scrollToItem(last);
        emit files->itemActivated(last);
        if(!pending.isEmpty())finishImage(true);
        while(rendering)paintFrame(true);
        wait();
        states["loaded"]=QFileInfo(current).fileName();
        states["selected"]=names().size()>0?files->currentRow():-1;
        states["preview"]=viewer->result().isNull()?"":viewer->result().pixelColor(3,3).name();
        inspect("selected_end");
        thumbSize->setValue(220);wait();inspect("selected_wide");
        require(files->currentItem()==last,"Cambio de selección al ampliar");
        if(files->count()>502){
            files->item(0)->setSelected(true);
            files->item(500)->setSelected(true);
            auto paths=selectedPaths();QJsonArray result;
            for(auto p:paths)result.append(QFileInfo(p).fileName());
            states["multi"]=result;
        }
    }
    if(QDir(sample).exists(".qa-stress")){
        // These thumbnails exercise the QImageReader fallback, using a BMP
        // payload under a TIFF extension that the native TIFF decoder rejects.
        openFolder("Qt");
        require(files->count()==3,"Controles del lector alternativo");
        for(int i=0;i<3;++i)thumbnail(i,files->item(i)->data(Qt::UserRole).toString());
        thumbnails.waitForDone();
        QString path=files->item(0)->data(Qt::UserRole).toString();
        require(QFileInfo(path).fileName()=="A.tiff" && QFile::remove(path),"Baja en el lector alternativo");
        emit files->itemActivated(files->item(0));
        collect();
        states["fallback"]=colors();

        thumbSize->setValue(132);
        openFolder("Ampliada");
        wait();
        require(files->count()==5002,"Faltan entradas de la carpeta ampliada");
        inspect("start_large");
        auto *bar=files->horizontalScrollBar();
        // Cross multiple viewports before pending reads have completed.
        for(int step:{90,30,65,1,98,24,50}) {
            bar->setValue(bar->maximum()*step/100);
            QCoreApplication::processEvents();
        }
        wait();inspect("middle");
        for(int size:{220,72,132,72,220}) {
            thumbSize->setValue(size);
            QCoreApplication::processEvents();
        }
        wait();inspect("resized");
        auto recordLast=[&](QString key){
            auto *last=files->item(files->count()-1);
            files->scrollToItem(last);
            bar->setValue(bar->maximum());
            wait();inspect(key);
            states[key+"_flags"]=last->data(Qt::UserRole+2).toInt();
        };
        recordLast("camera");
        bar->setValue(0);
        wait();inspect("back");
        states["evicted"]=!files->item(5001)->data(Qt::UserRole+1).isValid()
                && !files->item(5001)->data(Qt::UserRole+2).isValid() && files->item(5001)->icon().isNull();
        recordLast("revisit");
    }
    openFolder("Otra");
    wait();
    states["other"]=colors();
    states["after"]=names();
    states["viewer_file"]=QFileInfo(current).fileName();
    // Exercise the same two bounded folders and slider transitions as PySide.
    {
        thumbSize->setValue(132);
        openFolder("499");wait();
        auto *bar=files->horizontalScrollBar();
        bar->setValue(bar->maximum()/2);wait();
        auto middle=[&]{
            int x=files->viewport()->width()/2;
            for(int i=0;i<files->count();++i)
                if(files->visualItemRect(files->item(i)).right()>=x)return i;
            return -1;
        };
        QJsonObject anchor;
        anchor["before"]=middle();
        thumbSize->setValue(220);wait();
        anchor["after"]=middle();
        anchor["offset"]=bar->value();
        openFolder("500");wait();
        anchor["new"]=bar->value();
        states["position"]=anchor;
        openFolder("Otra");wait();
        thumbSize->setValue(132);
    }
    QJsonArray geometryChecks;
    for(int size:{1800,1440,1366,1280,1100,1024}){
        resize(size,900);settle();
        const auto rect=[&](QWidget *w){auto p=w->mapTo(this,QPoint(0,0));return QJsonArray{p.x(),p.y(),w->width(),w->height()};};
        auto *page=left->widget(0);
        QJsonObject row{{"width",width()},{"page",rect(page)},{"drives",rect(drives)},{"tree",rect(tree)},{"folder",rect(folder)}};
        for(auto *b:page->findChildren<QPushButton*>())if(b->text()=="Actualizar")row["refresh"]=rect(b);
        geometryChecks.append(row);
    }
    states["geometry"]=geometryChecks;
    QFile file(dir.filePath("rust.json"));
    require(file.open(QIODevice::WriteOnly|QIODevice::NewOnly),"Prueba repetida");
    file.write(QJsonDocument(states).toJson());
    return;
}
