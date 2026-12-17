    tabs->setCurrentIndex(1);
    choose("01.tiff");
    settle();
    const auto baseline=viewer->result().toImage();
    saveAs("base.tiff",save);
    auto *sharp=right->findChild<QSlider*>("slider_sharpen");
    auto *bright=right->findChild<QSlider*>("slider_render_brightness");
    require(sharp&&bright,"Controles ausentes");
    sharp->setValue(31);bright->setValue(43);settle();
    for(auto *group:{&colors.profiles,&detail.profiles,&decode.profiles}){
        group->name->setText("Prueba óptica");
        group->actions[0]->click();
        require(group->list->currentIndex()==1,"Fallo al registrar perfil");
        group->actions[3]->click();
    }
    measured["named_profiles"]=true;
    colors.reset->click();detail.reset->click();settle();
    require(sharp->value()==0&&bright->value()==0,"Fallo al restaurar");
    colors.profiles.actions[1]->click();
    detail.profiles.actions[4]->click();
    settle();
    require(sharp->value()==31&&bright->value()==43,"Fallo al recuperar");
    measured["apply_paste"]=true;
    choose("02.tiff");
    detail.profiles.actions[2]->click();settle();
    require(sharp->value()==31&&bright->value()==0,"Categoría contaminada");
    measured["apply_selection"]=true;
    choose("01.tiff");
    colors.reset->click();detail.reset->click();settle();
    require(viewer->result().toImage()==baseline,"No volvió al estado neutro");
    tool(9);viewer->selected(9,{31,31},{31,31});viewer->arm(0);
    tool(9);viewer->selected(9,{231,150},{231,150});viewer->arm(0);
    require(labRows.size()==2&&labRows.last().contains("ΔE00"),"Lectura Lab");
    measured["lab"]=labRows.last();
    region(8,{90,60},{450,300});settle();
    saveAs("crop.tiff",save);
    history(false);settle();
    saveAs("undo.tiff",save);
    history(true);settle();
    saveAs("redo.tiff",save);
    clearGeometry(false);settle();
    rotateImage(90);settle();
    saveAs("turn.tiff",save);
    clearGeometry(true);
    region(10,{50,50},{370,74});settle();
    saveAs("level.tiff",save);
    clearGeometry(true);settle();
    auto opt=visualSettings();
    opt["tone_curve_points"]=QJsonArray{QJsonArray{0.,0.},QJsonArray{0.25,0.43},QJsonArray{0.75,0.84},QJsonArray{1.,1.}};
    opt["tone_curve_enabled"]=true;
    setVisual(opt);settle();
    saveAs("curve.tiff",save);
    colors.advanced->click();settle();
    saveAs("linear.tiff",save);
    measured["actions_ok"]=true;
    choose("03.tiff");
    region(15,{25,25},{155,155});
    require(!measurement.isEmpty() && detail.metrics->rowCount()>5 && measurementText().contains("distance,esf"),"Medición inválida");
    measured["mtf"]=measurement["metrics"];
    edgeAction(1);edgeAction(6);
    require(measurement.isEmpty(),"Persistió un gráfico antiguo");
    choose("04.DNG");
    auto cacheTest=[&]{
        editor.cache_images({});
        auto answer=text(editor.finish_job(true));
        return QJsonDocument::fromJson(answer.toUtf8()).object();
    };
    auto firstCache=cacheTest(),secondCache=cacheTest();
    require(firstCache["created"].toInt()==1 && secondCache["reused"].toInt()==1,"Caché no verificada");
    auto rawScreen=viewer->result().toImage();
    choose("02.tiff");choose("04.DNG");
    require(rawScreen==viewer->result().toImage(),"Caché cambió la imagen");
    measured["cache"]=true;

    auto method=[&](){return QJsonDocument::fromJson(text(editor.recipe_json()).toUtf8()).object()["demosaic_algorithm"].toString();};
    auto orig=method(),next=orig=="ahd"?QString("linear"):QString("ahd");
    auto idx=decode.method->findData(next);
    require(idx>=0 && decode.method->isEnabled(),"Sin selector RAW");
    decode.method->setCurrentIndex(idx);
    emit decode.method->activated(idx);settle();
    require(method()==next,"El método RAW no se aplicó");
    history(false);settle();
    require(method()==orig,"No se deshizo el método RAW");
    measured["raw_method"]=next;
    QJsonArray algorithms;
    for(const auto &entry:raw_methods()){
        const QString expected=text(entry);
        int index=decode.method->findData(expected);
        require(index>=0,"Método ausente");
        decode.method->setCurrentIndex(index);emit decode.method->activated(index);settle();
        require(method()==expected && !viewer->result().isNull(),"Fallo de lectura RAW");
        algorithms.append(expected);
    }
    measured["methods"]=algorithms;
    require(editor.clear_cache()==1,"No se eliminó la caché de prueba");
    measured["cache_clear"]=true;
    auto language=DesktopLanguage();
    require(language.lookup("Archivo")=="File" && language.lookup("Revelado")=="Develop","Catálogo inglés");
    QTimer::singleShot(0,this,[&]{
        auto *dlg=qobject_cast<QDialog*>(QApplication::activeModalWidget());
        if(!dlg)return;
        auto *select=dlg->findChild<QComboBox*>("interfaceLanguage");
        if(!select){dlg->reject();return;}
        select->setCurrentIndex(select->findData("en"));
        dlg->findChild<QLineEdit*>("PROOF_SIGNER_NAME")->setText("Control local");
        for(auto *field:dlg->findChildren<QLineEdit*>())if(field->echoMode()==QLineEdit::Password)field->setText("never-serialize");
        dlg->findChild<QDialogButtonBox*>()->button(QDialogButtonBox::Ok)->click();
        if(dlg->isVisible())dlg->reject();
    });
    globalOptions();settle();
    auto pref=desktopPreferences();
    require(pref["language"].toString()=="en" && pref["PROOF_SIGNER_NAME"].toString()=="Control local" && !QJsonDocument(pref).toJson().contains("never-serialize"),"Preferencias");
    measured["preferences"]=true;
    inspect(4);finishInspection(true);
    require(report->toPlainText().contains("status"),"Diagnóstico de herramientas");
    measured["tools"]=true;

    using namespace distribution;
    QString fileName="ProbRAW-"+QStringLiteral("win-mac")+types().first();
    auto asset=[&](const QString &name){
        return QJsonObject{{"name",name},{"browser_download_url","https://github.com/"+repository+"/releases/download/v0.5/"+name}};
    };
    require(selectAsset({asset("../bad.exe"),asset("wrong.sig"),asset(fileName)})["name"].toString()==fileName,"Selección de paquete");
    require(!valid(asset("../p.exe"))&&!valid(asset("p\\x.exe")) && !valid(asset("C:p.exe")),"Ruta insegura de descarga");
    require(sha("sha256:"+QString(64,'a'))==QString(64,'a') && sha("a").isEmpty(),"Control del hash");
    measured["installer_selection"]=fileName;

    QJsonArray coverage;
    for(auto names:QList<QStringList>{{"Adobe RGB","sRGB"},{"ProPhoto RGB","Adobe RGB"},{"sRGB","ProPhoto RGB"},{demo.filePath("lab.icc"),"sRGB"}}){
        auto payload=QJsonDocument::fromJson(text(gamut_pair(bytes(names[0]),bytes(names[1]))).toUtf8()).object();
        require(payload["quads"].toArray().size()==600 && payload["wire"].toArray().size()==602,"Malla de color");
        coverage.append(payload["inside"]);
    }
    measured["gamut_counts"]=coverage;
    QTimer::singleShot(0,this,[&]{
        auto *dlg=qobject_cast<QDialog*>(QApplication::activeModalWidget());
        if(!dlg)return;
        auto *view=dlg->findChild<QWidget*>("gamutPlot");
        auto *mode=dlg->findChild<QComboBox*>("gamutMode");
        auto *slider=dlg->findChild<QSlider*>();
        auto *status=dlg->findChild<QLabel*>("gamutStatus");
        if(view&&mode&&slider&&status&&status->text().contains("602")){
            auto original=view->grab().toImage();
            mode->setCurrentIndex(1);
            auto slice=view->grab().toImage();
            slider->setValue(28);
            auto darker=view->grab().toImage();
            measured["gamut_interaction"]=!original.isNull() && original!=slice && slice!=darker;
        }
        dlg->reject();
    });
    compareGamuts();require(measured["gamut_interaction"].toBool(),"Comparador de perfiles");
