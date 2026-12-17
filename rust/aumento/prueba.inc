    void inspectStartup() {
        const auto out=QDir(qEnvironmentVariable("QA_OUT"));
        const auto data=QImage(out.filePath("entrada.png")).convertToFormat(QImage::Format_RGB888);
        QFile input(out.filePath("pasos.json"));
        require(!testing && !data.isNull() && out.isAbsolute() && input.open(QIODevice::ReadOnly),
            "No se puede cargar la prueba del visor");
        const auto steps=QJsonDocument::fromJson(input.readAll()).array();
        auto settle=[](){
            for(int i=0;i<5;++i) QCoreApplication::processEvents();
        };
        auto button=[this](QString text){
            for(auto *b:toolbar->findChildren<QToolButton*>())
                if(b->text()==text){b->click();return;}
            throw std::runtime_error(bytes("Falta "+text));
        };
        auto key=[](QWidget *target,Qt::Key k,bool press,Qt::KeyboardModifiers mods=Qt::NoModifier){
            QKeyEvent e(press?QEvent::KeyPress:QEvent::KeyRelease,k,mods,k==Qt::Key_Space?" ":"");
            QApplication::sendEvent(target,&e);
        };
        auto wheel=[](Viewer *v,int delta){
            auto *target=v->viewport();
            const auto pt=QPoint(96,102);
            QWheelEvent e(pt,target->mapToGlobal(pt),QPoint(),QPoint(0,delta),Qt::NoButton,
                Qt::NoModifier,Qt::NoScrollPhase,false);
            QApplication::sendEvent(target,&e);
        };
        auto mouse=[](Viewer *v,QEvent::Type type,QPoint pt){
            auto *target=v->viewport();
            QMouseEvent e(type,pt,target->mapToGlobal(pt),type==QEvent::MouseMove?Qt::NoButton:Qt::LeftButton,
                type==QEvent::MouseButtonRelease?Qt::NoButton:Qt::LeftButton,Qt::NoModifier);
            QApplication::sendEvent(target,&e);
        };
        auto drag=[&](Viewer *v,QPoint delta,bool release=true){
            const auto pt=QPoint(v->width()/2,v->height()/2);
            mouse(v,QEvent::MouseButtonPress,pt);
            mouse(v,QEvent::MouseMove,pt+delta);
            if(release)mouse(v,QEvent::MouseButtonRelease,pt+delta);
        };
        resize(1440,900);
        tabs->setCurrentIndex(1);
        show();
        activateWindow();
        settle();
        files->setFocus();
        viewer->display(data);
        before->display(data);
        int selectedCount=0;
        viewer->selected=[&](int,QPointF,QPointF){++selectedCount;};
        settle();
        require(isActiveWindow() && QApplication::platformName()=="offscreen","Ventana de ensayo inactiva");
        QJsonObject trace;
        for(auto step:steps){
            auto spec=step.toArray();
            const auto name=spec.at(0).toString(), act=spec.at(1).toString();
            for(int i=0;i<spec.at(2).toInt(1);++i){
                if(act=="fit")button("Encajar");
                else if(act=="in")button("Ampliar");
                else if(act=="out")button("Reducir");
                else if(act=="actual")button("Zoom 1:1");
                else if(act=="compare")compare->click();
                else if(act=="wheel"||act=="back"||act=="leftwheel")wheel(act=="leftwheel"?before:viewer,act=="back"?-120:120);
                else if(act=="equal"||act=="plus"||act=="minus"){
                    const auto k=act=="equal"?Qt::Key_Equal:act=="plus"?Qt::Key_Plus:Qt::Key_Minus;
                    key(files,k,true,Qt::ControlModifier);
                    key(files,k,false,Qt::ControlModifier);
                }else if(act=="drag"||act=="leftdrag")drag(act=="drag"?viewer:before,{-63,37});
                else if(act=="edge")drag(viewer,{970,870});
                else if(act=="space"){
                    files->setFocus();
                    viewer->arm(15);
                    key(files,Qt::Key_Space,true);
                }else if(act=="hold")drag(viewer,{-81,-67},false);
                else if(act=="release")mouse(viewer,QEvent::MouseButtonRelease,{viewer->width()/2-81,viewer->height()/2-67});
                else if(act=="unspace")key(files,Qt::Key_Space,false);
                else if(act=="text"){
                    viewer->arm(0);
                    tabs->setCurrentIndex(0);
                    session.name->setText("AB");
                    session.name->setCursorPosition(1);
                    session.name->setFocus();
                    settle();
                    key(session.name,Qt::Key_Space,true);
                    key(session.name,Qt::Key_Space,false);
                    tabs->setCurrentIndex(1);
                    files->setFocus();
                }else if(act=="rotate")viewer->geometryState({{"rotation_degrees",90}});
                else throw std::runtime_error(bytes(act));
                settle();
            }
            QJsonObject state{{"label",viewer->scaleText->text()},{"selected",selectedCount},
                              {"tool",viewer->tool==15},{"text",name=="texto"?session.name->text():QString()}};
            auto record=[&](QString side,Viewer *v) {
                auto *panel=v->viewport();
                const auto matrix=v->viewportTransform();
                const auto rect=matrix.mapRect(QRectF(data.rect()));
                auto micro=[](double n){return qRound64(n*1e6);};
                state[side]=QJsonObject{{"size",QJsonArray{v->width(),v->height()}},
                    {"scale",micro(v->scaleFactor())},{"cursor",int(panel->cursor().shape())},
                    {"rect",QJsonArray{micro(rect.x()),micro(rect.y()),micro(rect.width()),micro(rect.height())}}};
                require(v->grab().save(out.filePath("rust-"+name+"-"+side+".png")),"Falta una captura");
            };
            if(compare->isChecked()){
                record("antes",before);
                record("despues",viewer);
            }else record("solo",viewer);
            trace[name]=state;
        }
        QFile result(out.filePath("rust.json"));
        require(result.open(QIODevice::NewOnly|QIODevice::WriteOnly),"Directorio de prueba reutilizado");
        result.write(QJsonDocument(trace).toJson());
        require(close(),"No se pudo cerrar");
    }
