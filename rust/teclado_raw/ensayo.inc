{
    require(testAttribute(Qt::WA_DontShowOnScreen) && QApplication::platformName()=="offscreen" &&
        QDir(sample).exists(".qa-teclado"),"Falta el directorio de ensayo");
    QApplication::setActiveWindow(this);
    settle();
    QJsonObject states;
    auto file=[&](QString name){return QDir(sample).absoluteFilePath("Originales/"+name+".tiff");};
    if(QDir(sample).exists(".qa-reabrir")){
        for(QString name:{"MTF","Color","Conjunto"}){
            const auto path=file(name);
            QJsonObject observed;
            try{
                editor.start_image(bytes(path),"");
                (void)editor.finish_image(true);
                observed["open"]=true;
                observed["measurement"]=!text(editor.restore_measurement()).isEmpty();
                auto samples=QJsonDocument::fromJson(text(editor.sample_state()).toUtf8()).object();
                observed["samples"]=samples["table"].toArray().size();
            }catch(const std::exception &e){
                observed["open"]=false;
                observed["error"]=QString::fromUtf8(e.what());
            }
            try{
                auto saved=text(editor.saved_measurement(bytes(path)));
                observed["read"]=true;
                observed["stored"]=saved!="null";
            }catch(const std::exception &e){
                observed["read"]=false;
                observed["reason"]=QString::fromUtf8(e.what());
            }
            states[name]=observed;
        }
        QFile outFile(dir.filePath("rust.json"));
        require(outFile.open(QIODevice::WriteOnly|QIODevice::NewOnly),"Prueba repetida");
        outFile.write(QJsonDocument(states).toJson());
        return;
    }
    auto photo=file("Carta");
    openImage(photo);
    finishImage(true);
    paintFrame(true);
    for(int i=0;i<20 && progress.showingResult();++i)settle();
    require(tabs->currentIndex()==1 && files->count()>0 && !progress.showingResult(),"Falta la foto");
    thumbnails.waitForDone();
    QCoreApplication::sendPostedEvents(this,QEvent::MetaCall);
    right->setCurrentIndex(3);
    auto *method=decode.method;
    method->setFocus(Qt::TabFocusReason);
    settle();
    auto menu=[&]{
        method->showPopup();
        QCoreApplication::processEvents();
        require(method->view()->isVisible(),"No se abrió Método");
    };
    auto press=[&](int key){
        auto *w=method->view()->isVisible()?static_cast<QWidget*>(method->view()):method;
        for(auto type:{QEvent::KeyPress,QEvent::KeyRelease}){
            QKeyEvent e(type,key,Qt::NoModifier);
            QApplication::sendEvent(w,&e);
        }
        QCoreApplication::processEvents();
    };
    QJsonArray methods;
    for(int i=0;i<method->count();i++)
        methods.append(QJsonArray{method->itemData(i).toString(),method->model()->index(i,0).flags().testFlag(Qt::ItemIsEnabled)});
    states["methods"]=methods;
    QJsonArray actions;
    auto step=[&](QString name,QList<int> keys,int accept=Qt::Key_Return){
        const auto initial=method->currentData().toString();
        menu();
        auto selected=[&]{return method->itemData(method->view()->currentIndex().row()).toString();};
        for(int key:keys)press(key);
        const auto highlight=selected();
        const auto inFlight=method->currentData().toString();
        press(accept);
        settle();
        const auto recipe=QJsonDocument::fromJson(text(editor.recipe_json()).toUtf8()).object();
        actions.append(QJsonArray{name,initial,inFlight,highlight,method->currentData().toString(),
            recipe["demosaic_algorithm"],method->view()->isVisible()});
    };
    step("cancel-end",{Qt::Key_End},Qt::Key_Escape);
    step("end",{Qt::Key_End});
    step("home",{Qt::Key_Home});
    step("down",{Qt::Key_Down});
    step("end-up",{Qt::Key_End,Qt::Key_Up});
    step("home-down",{Qt::Key_Home,Qt::Key_Down});
    step("end-down",{Qt::Key_End,Qt::Key_Down});
    step("cancel-home",{Qt::Key_Home},Qt::Key_Escape);
    step("home-up",{Qt::Key_Home,Qt::Key_Up});
    press(Qt::Key_End);
    settle();
    QString last=method->currentData().toString();
    press(Qt::Key_Home);
    settle();
    states["closed"]=QJsonArray{last,method->currentData().toString()};
    states["actions"]=actions;
    auto sampleColor=[&]{
        auto cmd=QStringLiteral(R"({"op":"add","x":63,"y":42,"matrix":"5x5","session_name":"QA"})");
        editor.sample_action(bytes(cmd));
        require(!text(editor.take_samples(true)).isEmpty(),"No se leyó la muestra");
    };
    auto measure=[&]{
        auto search=editor.auto_edge(22,16,100,100);
        auto data=search->current_measurement();
        require(editor.save_measurement(data,4.1,"manual_pixel_pitch","QA"),"No se guardó MTF");
    };
    for(QString label:{"Color","MTF","Conjunto"}){
        const auto path=file(label);
        editor.start_image(bytes(path),"");
        editor.finish_image(true);
        if(label!="Color")measure();
        if(label!="MTF")sampleColor();
        require(QFile::copy(path+".probraw.json",dir.filePath(label+".json")),"Falta la mochila");
    }
    QFile outFile(dir.filePath("rust.json"));
    require(outFile.open(QIODevice::WriteOnly|QIODevice::NewOnly),"Prueba repetida");
    outFile.write(QJsonDocument(states).toJson());
    return;
}
