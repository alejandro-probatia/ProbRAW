// Driver inserted in a temporary build only. All paths refer to a generated session.
{
    const QDir root(sample);
    require(root.exists(".qa-monitor") && root.exists(".cache-plan") &&
        testAttribute(Qt::WA_DontShowOnScreen) && QApplication::platformName()=="offscreen",
        "Este ensayo requiere una sesión temporal y Qt fuera de pantalla");
    QApplication::setActiveWindow(this);
    QApplication::setCursorFlashTime(0);
    QFile plan(root.filePath(".cache-plan"));
    require(plan.open(QIODevice::ReadOnly),"Sin secuencia");
    const auto commands=QJsonDocument::fromJson(plan.readAll()).array();
    QJsonObject data;
    QJsonArray prompts;
    bool confirm=true;
    QJsonObject errorDetail;
    QString detailName;
    QTimer answer;
    connect(&answer,&QTimer::timeout,this,[&]{
        auto *modal=QApplication::activeModalWidget();
        if(modal && modal->objectName()=="rawCacheReport"){
            auto *view=modal->findChild<QPlainTextEdit*>();
            if(view){
                if(!detailName.isEmpty())errorDetail["captured"]=modal->grab().save(dir.filePath(detailName+".png"));
                errorDetail["text"]=view->toPlainText();
                errorDetail["readOnly"]=view->isReadOnly();
                for(auto *b:modal->findChildren<QPushButton*>())if(b->text()=="Copiar errores"){
                    b->click();
                    errorDetail["copied"]=QApplication::clipboard()->text()==view->toPlainText();
                }
            }
            modal->close();
            return;
        }
        if(auto *box=qobject_cast<QMessageBox*>(modal)){
            prompts.append(QJsonArray{box->windowTitle(),box->text(),confirm});
            if(auto *button=box->button(confirm?QMessageBox::Yes:QMessageBox::No))button->click();
            else box->reject();
        }
    });
    answer.start(10);
    auto wait=[&]{
        QElapsedTimer clock;clock.start();
        do {
            QCoreApplication::processEvents();
            QThread::msleep(5);
        }while((clock.elapsed()<240 || buildingCache || !pending.isEmpty() || rendering ||
            editor.decoding() || selectionDelay.isActive() || thumbnails.activeThreadCount() ||
            detailDelay.isActive() || timer.isActive()) && clock.elapsed()<60000);
        require(clock.elapsed()<60000,"Tarea de caché sin terminar");
    };
    auto choose=[&](QString name){
        for(int i=0;i<files->count();++i){
            if(QFileInfo(files->item(i)->data(Qt::UserRole).toString()).fileName()==name){
                files->setCurrentRow(i,QItemSelectionModel::ClearAndSelect);
                wait();
                require(loaded && QFileInfo(current).fileName()==name,"Selección fallida");
                return;
            }
        }
        throw std::runtime_error("Falta una imagen de control");
    };
    const auto tools=toolbar->findChildren<QToolButton*>();
    require(tools.size()==14,"Barra incompleta");
    require(tools[12]->grab().save(dir.filePath("foto.png")) && tools[13]->grab().save(dir.filePath("carpeta.png")),"Sin iconos");
    tabs->setCurrentIndex(1);
    activate(root.absolutePath(),false);
    auto stop=[&](){return statusBar()->findChild<QPushButton*>("cancelRawCache");};
    auto snapshotState=[&](){
        auto *b=stop();
        auto *details=statusBar()->findChild<QPushButton*>("cacheDetails");
        return QJsonObject{
            {"selected",QFileInfo(current).fileName()},{"busy",buildingCache},
            {"status",statusBar()->currentMessage()},{"scope",progress.status->text()},
            {"phase",progress.phase->text()},{"value",progress.bar->value()},
            {"max",progress.bar->maximum()},{"timer",timer.isActive()},
            {"available",centralWidget()->isEnabled() && menuBar()->isEnabled()},
            {"cancel",b && b->isVisible() && b->isEnabled()},
            {"button",b && b->isVisible()?b->text():""},
            {"focus",b && b->hasFocus()},
            {"visible",b && b->isVisible() && b->visibleRegion().boundingRect().size()==b->size()},
            {"readable",b && b->width()>=b->sizeHint().width() && b->height()>=b->fontMetrics().height()},
            {"details",details && details->isVisible() && details->isEnabled()
                && details->visibleRegion().boundingRect().size()==details->size() && details->width()>=details->sizeHint().width()},
            {"file_count",files->count()}
        };
    };
    for(const auto &entry:commands){
        auto cmd=entry.toObject();
        auto label=cmd["id"].toString();
        QJsonObject result;
        if(cmd.contains("width"))resize(cmd["width"].toInt(),900);
        if(cmd.contains("dir")){
            setDirectory(root.filePath(cmd["dir"].toString()),true);
            wait();
        }
        if(cmd.contains("photo"))choose(cmd["photo"].toString());
        if(cmd.contains("replace")){
            QFile input(root.filePath(cmd["replace"].toString()));
            require(current.startsWith(root.absolutePath()+"/") && QFileInfo(current).fileName()=="Prueba.dng"
                && input.open(QIODevice::ReadOnly),"Solo se permite sustituir la copia de prueba");
            QSaveFile outFile(current);
            require(outFile.open(QIODevice::WriteOnly) && outFile.write(input.readAll())==input.size() && outFile.commit(),"No se pudo sustituir la copia");
        }
        events->clear();
        prompts=QJsonArray{};
        confirm=cmd["yes"].toBool(true);
        result["before"]=snapshotState();
        if(cmd.contains("clean")){
            globalOptions();
            require(preferencesDialog,"Sin configuración");
            QPushButton *purge=nullptr;
            for(auto *b:preferencesDialog->findChildren<QPushButton*>())if(b->text()=="Limpiar caché")purge=b;
            require(purge && purge->isEnabled(),"No se ofrece la limpieza");
            purge->click();
            result["message"]=statusBar()->currentMessage();
            if(preferencesDialog)preferencesDialog->reject();
        }else{
            auto *b=tools[cmd["one"].toBool()?12:13];
            const auto pt=b->rect().center();
            require(b->isEnabled() && childAt(b->mapTo(this,pt))==b,"No se puede pulsar la herramienta");
            for(auto t:{QEvent::MouseButtonPress,QEvent::MouseButtonRelease}){
                QMouseEvent mouse(t,pt,b->mapToGlobal(pt),Qt::LeftButton,
                    t==QEvent::MouseButtonPress?Qt::LeftButton:Qt::NoButton,Qt::NoModifier);
                QApplication::sendEvent(b,&mouse);
            }
            result["start"]=snapshotState();
            if(buildingCache && cmd.contains("stop")){
                if(stop() && stop()->isVisible()){
                    require(grab().save(dir.filePath(label+"-activa.png")),"Sin captura inicial");
                }
                QCloseEvent close;
                QApplication::sendEvent(this,&close);
                result["refused"]=!close.isAccepted();
                if(auto *button=stop();button && button->isVisible()){
                    if(cmd["stop"]=="boton"){
                        const auto pt=button->rect().center();
                        result["hit"]=childAt(button->mapTo(this,pt))==button;
                    }
                    if(cmd["stop"]=="escape"){
                        QKeyEvent esc(QEvent::KeyPress,Qt::Key_Escape,Qt::NoModifier);
                        QApplication::sendEvent(button,&esc);
                    }else{
                        const auto point=button->rect().center();
                        for(auto type:{QEvent::MouseButtonPress,QEvent::MouseButtonRelease}){
                            QMouseEvent click(type,point,button->mapToGlobal(point),Qt::LeftButton,
                                type==QEvent::MouseButtonPress?Qt::LeftButton:Qt::NoButton,Qt::NoModifier);
                            QApplication::sendEvent(button,&click);
                        }
                    }
                    result["stopping"]=snapshotState();
                    require(grab().save(dir.filePath(label+"-fin.png")),"Sin captura de detención");
                }
            }
        }
        wait();
        result["after"]=snapshotState();
        result["events"]=events->toPlainText();
        result["prompts"]=prompts;
        if(cmd["capture"].toBool())require(grab().save(dir.filePath(label+".png")),"Sin captura de resultado");
        if(auto *details=statusBar()->findChild<QPushButton*>("cacheDetails");details && details->isVisible() && !cmd.contains("clean")){
            errorDetail=QJsonObject();
            detailName=cmd["capture"].toBool()?label+"-detalle":QString();
            details->click();
            result["detail"]=errorDetail;
        }
        data[label]=result;
    }
    answer.stop();
    QFile report(dir.filePath("rust.json"));
    require(report.open(QIODevice::WriteOnly|QIODevice::NewOnly),"Destino ocupado");
    report.write(QJsonDocument(data).toJson());
    return;
}
