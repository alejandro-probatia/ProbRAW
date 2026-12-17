{
    require(testAttribute(Qt::WA_DontShowOnScreen) && QApplication::platformName()=="offscreen"
          && QDir(sample).exists(".qa-unidades"), "La prueba requiere carpetas temporales");
    QApplication::setActiveWindow(this);
    tabs->setCurrentIndex(1);
    left->setCurrentIndex(0);
    auto *page=left->widget(0);
    QPushButton *refresh=nullptr;
    for(auto *b:page->findChildren<QPushButton*>())if(b->text()=="Actualizar")refresh=b;
    require(refresh,"Sin botón Actualizar");
    auto childIndex=[&](const QModelIndex &parent,const QString &wanted){
        for(int i=0;i<fs->rowCount(parent);i++){
            auto idx=fs->index(i,0,parent);
            if(fs->fileName(idx)==wanted)return idx;
        }
        return QModelIndex();
    };
    const auto origin=QDir(sample).absoluteFilePath("Originales");
    const auto chartPath=QDir(origin).absoluteFilePath("Carta.tiff");
    openImage(chartPath);
    finishImage(true);
    paintFrame(true);
    settle();
    auto originalIndex=[&]{return childIndex(tree->rootIndex(),"Originales");};
    require(originalIndex().isValid(),"Falta la carpeta de prueba");
    tree->expand(originalIndex());
    tree->expand(childIndex(tree->rootIndex(),"Otra"));
    settle();settle();
    const auto selectedPhoto=files->currentItem();
    require(selectedPhoto && current==chartPath,"Falta la foto activa");
    QJsonObject states,branches;
    auto list=[&](const QModelIndex &parent){
        QStringList items;
        if(parent.isValid())for(int i=0;i<fs->rowCount(parent);++i) {
            auto name=fs->fileName(fs->index(i,0,parent));
            if(QStringList{"Antes","Retirar","Después","Nueva ñ","Originales","Otra","Anterior"}.contains(name))
                items.append(name);
        }
        items.sort();
        return QJsonArray::fromStringList(items);
    };
    auto capture=[&](const QString &name){
        auto root=tree->rootIndex();
        auto branch=originalIndex();
        auto other=childIndex(root,"Otra");
        branches[name]=QJsonObject{{"root",list(root)},{"child",list(branch)},{"other",list(other)},
            {"expanded",tree->isExpanded(branch)},{"otherExpanded",tree->isExpanded(other)},
            {"selection",tree->currentIndex()==branch && tree->selectionModel()->isSelected(branch)},
            {"photo",current==chartPath && files->currentItem()==selectedPhoto && loaded},
            {"folder",folder->toolTip()==origin},{"drives",drives->count()}};
    };
    auto keyboard=[&](int key){
        auto *focus=QApplication::focusWidget();
        require(focus,"Sin foco");
        QKeyEvent press(QEvent::KeyPress,key,Qt::NoModifier);
        QKeyEvent release(QEvent::KeyRelease,key,Qt::NoModifier);
        QApplication::sendEvent(focus,&press);
        QApplication::sendEvent(focus,&release);
    };
    auto clickRefresh=[&]{
        QPoint pos=refresh->rect().center();
        require(childAt(refresh->mapTo(this,pos))==refresh,"Destino equivocado al pulsar");
        const auto win=refresh->mapTo(this,pos),global=refresh->mapToGlobal(pos);
        for(bool down:{true,false}) {
            QMouseEvent ev(down?QEvent::MouseButtonPress:QEvent::MouseButtonRelease,
                pos,win,global,Qt::LeftButton,down?Qt::LeftButton:Qt::NoButton,Qt::NoModifier);
            QApplication::sendEvent(refresh,&ev);
        }
    };
    int clicks=0;
    auto countRefresh=connect(refresh,&QPushButton::clicked,this,[&]{++clicks;});
    capture("initial");
    states["selectionAtStart"]=tree->findChildren<QItemSelectionModel*>().size();
    for(const auto &base:QStringList{sample,origin}){
        QDir place(base);
        require(place.mkdir("Nueva ñ") && place.rename("Antes","Después") && place.rmdir("Retirar"),
            "No se pudo preparar el cambio de carpetas");
    }
    settle();
    capture("pending");
    clickRefresh();
    settle();settle();settle();
    capture("mouse");
    for(const auto &base:QStringList{sample,origin}){
        QDir place(base);
        require(place.rename("Después","Antes") && place.rmdir("Nueva ñ"),
            "No se pudo preparar el segundo cambio");
    }
    drives->setFocus(Qt::TabFocusReason);
    keyboard(Qt::Key_Tab);
    require(refresh->hasFocus(),"Tab no alcanzó Actualizar");
    keyboard(Qt::Key_Space);
    settle();settle();settle();
    capture("keyboard");
    for(int i=0;i<8;++i)clickRefresh();
    settle();settle();settle();
    capture("repeat");
    // Deferred deletes must also finish after successive clicks.
    QCoreApplication::sendPostedEvents(nullptr,QEvent::DeferredDelete);
    states["models"]=findChildren<QFileSystemModel*>().size();
    states["selectionModels"]=tree->findChildren<QItemSelectionModel*>().size();
    disconnect(countRefresh);
    states["clicks"]=clicks;
    states["tree"]=branches;
    QJsonArray sizes;
    auto rect=[&](QWidget *w){auto pos=w->mapTo(this,QPoint());return QJsonArray{pos.x(),pos.y(),w->width(),w->height()};};
    auto measure=[&](int id){
        settle();
        QJsonObject row{{"window",width()},{"page",rect(page)},{"tree",rect(tree)},{"folder",rect(folder)},
            {"drives",rect(drives)},{"refresh",rect(refresh)},{"needed",refresh->sizeHint().width()},
            {"rootTip",drives->toolTip()==drives->currentText()},{"index",id}};
        int points=0;
        for(auto *widget:QList<QWidget*>{drives,refresh}){
            for(int x:{3,widget->width()/2,widget->width()-4})
                for(int y:{3,widget->height()/2,widget->height()-4}){
                    auto *at=childAt(widget->mapTo(this,QPoint(x,y)));
                    if(at==widget || widget->isAncestorOf(at))points++;
                }
        }
        auto *group=qobject_cast<QGroupBox*>(page);
        require(group,"Página del explorador");
        row["heading"]=group->title();
        row["headingWidth"]=group->fontMetrics().horizontalAdvance(group->title());
        row["fullName"]=group->accessibleName()=="Explorador de unidades y carpetas"
            && group->toolTip()==group->accessibleName();
        row["hits"]=points;
        sizes.append(row);
    };
    for(int size:{1800,1440,1366,1280,1100,1024}){resize(size,900);measure(size);}
    resize(1800,900);
    for(int n:{215,235,260,280,300,320,340,450,620,280}){
        split->setSizes({n,split->width()-n-370,370});
        measure(n);
    }
    states["sizes"]=sizes;
    const auto driveName=drives->currentText();
    const auto activeFolder=folder->text();
    {
        QSignalBlocker guard(drives);
        drives->setItemText(drives->currentIndex(),QDir::toNativeSeparators("Unidad de prueba"));
        folder->setText(QDir::toNativeSeparators("Unidad de prueba/Proyecto de fotografía/Originales"));
    }
    for(int n:{215,280,450}){
        split->setSizes({n,split->width()-n-370,370});
        settle();
        require(page->grab().save(dir.filePath(QString("panel-%1.png").arg(n))),"Captura no disponible");
    }
    folder->setText(activeFolder);
    drives->setItemText(drives->currentIndex(),driveName);
    const auto other=childIndex(tree->rootIndex(),"Otra");
    tree->setCurrentIndex(other);
    clickRefresh();
    settle();settle();settle();
    states["independent"]=tree->currentIndex()==childIndex(tree->rootIndex(),"Otra")
        && folder->toolTip()==origin && current==chartPath && files->currentItem()==selectedPhoto;
    require(QDir(sample).rmdir("Otra/Anterior") && QDir(sample).rmdir("Otra"),"No se pudo retirar la rama");
    clickRefresh();
    settle();settle();settle();
    states["removed"]=!childIndex(tree->rootIndex(),"Otra").isValid() && originalIndex().isValid()
        && tree->currentIndex()==originalIndex() && current==chartPath && files->currentItem()==selectedPhoto;
    const auto prior=folder->text();
    const auto longPath=QString("Unidad de prueba/")+QString(100,'W')+"/Originales";
    folder->setText(longPath);
    split->setSizes({235,split->width()-605,370});
    settle();
    states["wrap"]=folder->height()>=folder->heightForWidth(folder->width())
        && folder->text()==longPath && folder->height()>=4*folder->fontMetrics().height()
        && tree->height()>=260 && page->rect().contains(tree->mapTo(page,tree->rect().bottomRight()));
    folder->setText(prior);
    QDir temp(sample);
    require(temp.mkpath("Efímera/Sesión"),"No se pudo crear la rama temporal");
    const auto missing=temp.absoluteFilePath("Efímera/Sesión");
    browseDirectory(missing);
    settle();settle();
    require(temp.rmdir("Efímera/Sesión") && temp.rmdir("Efímera"),"No se pudo retirar la carpeta activa");
    clickRefresh();
    settle();settle();settle();
    states["missing"]=QJsonObject{
        {"folder",folder->toolTip()==missing},
        {"root",fs->rootPath()==temp.absolutePath()},
        {"removed",!childIndex(tree->rootIndex(),"Efímera").isValid()},
        {"notice",statusBar()->currentMessage()==tr("Directorio no encontrado:")+" "+QDir::toNativeSeparators(missing)}
    };
    require(temp.mkpath("Efímera/Sesión"),"No se pudo restaurar la carpeta");
    clickRefresh();
    settle();settle();settle();
    states["restored"]=folder->toolTip()==missing && fs->filePath(tree->currentIndex())==missing
        && tree->selectionModel()->isSelected(tree->currentIndex());
    QFile file(dir.filePath("rust.json"));
    require(file.open(QIODevice::WriteOnly|QIODevice::NewOnly),"Prueba repetida");
    file.write(QJsonDocument(states).toJson());
    return;
}
