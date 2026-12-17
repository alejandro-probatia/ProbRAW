// Widget state for the chart editor. The worker receives a value snapshot.
    QComboBox *profileType=new QComboBox,*profileFormat=new QComboBox,*profileModel=new QComboBox,*profileQuality=new QComboBox;
    QCheckBox *profileFallback=new QCheckBox("Permitir respaldo");
    QDoubleSpinBox *profileConfidence=new QDoubleSpinBox;
    QLineEdit *profileExtra=new QLineEdit("-u -R");
    QLabel *pointsLabel=ui::note("Puntos: 0/4","font-size: 12px; color: #d8d8d8;");
    QLabel *profileSummary=ui::note<ui::ProfileNote>("Sin ICC generado","font-size: 12px; color: #d8d8d8;");
    QPlainTextEdit *profileOutput=new QPlainTextEdit;
    bool profileChanged=false;
    ProfileSetup profileSetup() const{
        return {profileType->currentIndex()==1,profileConfidence->value(),profileFallback->isChecked(),
                bytes(profileModel->currentData().toString()),bytes(profileQuality->currentData().toString()),bytes(profileExtra->text().trimmed())};
    }
    void applyProfile(){
        if(!profileChanged)return;
        auto options=profileSetup();
        editor.configure_chart(options);
        profileChanged=false;
    }
    void readProfile(const QJsonObject &sessionData={},bool reset=false){
        QScopedValueRollback<bool> guard(updating,true);
        if(reset){
            profileType->setCurrentIndex(sessionData["profile_chart_type"]=="it8"?1:0);
            profileConfidence->setValue(sessionData["profile_min_confidence"].toDouble(.35));
            profileFallback->setChecked(sessionData["profile_allow_fallback_detection"].toBool());
            profileFormat->setCurrentIndex(0);
            profileSummary->setText("Sin ICC generado");
            profileOutput->clear();
        }
        auto recipe=QJsonDocument::fromJson(text(editor.recipe_json()).toUtf8()).object();
        auto args=recipe["argyll_colprof_args"].toArray();
        if(args==QJsonArray{"-qm","-as","-u","-R"})args[1]="-al";
        QStringList extra;
        profileModel->setCurrentIndex(0);
        profileQuality->setCurrentIndex(1);
        for(auto entry:args){
            const auto arg=entry.toString();
            int idx=profileModel->findData(arg);
            if(idx>=0)profileModel->setCurrentIndex(idx);
            else if(arg.size()==3&&arg.startsWith("-q")&&profileQuality->findData(arg.mid(2))>=0)
                profileQuality->setCurrentIndex(profileQuality->findData(arg.mid(2)));
            else{
                auto value=arg;
                if(arg.contains(QRegularExpression(R"([\s\\"'])"))){
                    value.replace("'","'\\''");
                    value="'"+value+"'";
                }
                extra<<value;
            }
        }
        for(const auto &value:QStringList{"-u","-R"})if(!extra.contains(value))extra<<value;
        profileExtra->setText(extra.join(' '));
        profileChanged=false;
    }
    QString profileFilename(QString path)const{
        if(path.isEmpty())return path;
        QFileInfo info(path);
        auto stem=path;
        if(!info.suffix().isEmpty())stem.chop(info.suffix().size()+1);
        return stem+profileFormat->currentText();
    }
    void profileForm(QGridLayout *form,QLineEdit *out){
        form->addWidget(profileFallback,9,1,1,2);
        form->addWidget(new QLabel("Formato ICC"),10,0);
        profileFormat->addItems({".icc",".icm"});
        form->addWidget(profileFormat,10,1,1,2);
        form->addWidget(new QLabel("Tipo de perfil ICC"),11,0);
        const QString optionsHelp="Tipo de perfil ICC:\n- Lab cLUT (-al): recomendado. Modela la relacion RGB de camara lineal -> Lab D50 con la tabla robusta de Argyll y reduce dominantes que una matriz simple puede dejar sin corregir.\n- Matriz + curvas por canal (-as): modelo compacto y conservador, util si una cLUT no es compatible con un flujo externo concreto.\n- Matriz + gamma comun (-ag): modelo matricial con respuesta tonal mas simple.\n- Solo matriz (-am): prueba tecnica; no modela respuesta tonal.\n- XYZ cLUT (-ax): tabla en XYZ; avanzada y menos robusta con cartas escasas o irregularmente distribuidas.\n\nCalidad colprof:\n- Low: rapido para pruebas.\n- Medium: recomendado por defecto.\n- High/Ultra: mas calculo; util solo si la captura y la validacion son solidas.\n\nArgumentos extra recomendados:\n- -u: en perfiles de entrada, escala automaticamente el punto blanco para permitir extrapolacion.\n- -R: restringe blanco <= 1.0 y mantiene negro/primarios positivos.\n\nSi aparecen avisos de altas luces, revisa exposicion, blancos y referencia Lab antes de endurecer la calidad o cambiar de modelo.";
        profileModel->addItem("Recomendado: Lab cLUT (-al)","-al");
        profileModel->setItemData(0,"Lab cLUT. Genera una tabla de correccion en Lab. Es el preset recomendado para el flujo actual porque Argyll lo usa como modelo robusto por defecto y, combinado con -u -R, evita dominantes que el modelo shaper+matrix no siempre corrige.",Qt::ToolTipRole);
        profileModel->addItem("Matriz + curvas por canal (-as)","-as");
        profileModel->setItemData(1,"Shaper + matrix. Ajusta una matriz 3x3 de camara a XYZ/Lab y curvas tonales por canal. Es un modelo compacto y conservador, pero puede no corregir bien desviaciones cromaticas de camara reales con algunas cartas.",Qt::ToolTipRole);
        profileModel->addItem("Matriz + gamma comun (-ag)","-ag");
        profileModel->setItemData(2,"Gamma + matrix. Similar al modo recomendado, pero usa una respuesta tonal mas simple. Puede servir para camaras muy regulares, aunque suele ser menos flexible que shaper + matrix.",Qt::ToolTipRole);
        profileModel->addItem("Solo matriz colorimetrica (-am)","-am");
        profileModel->setItemData(3,"Matrix only. Solo calcula la matriz colorimetrica; no modela la respuesta tonal. Es util para pruebas tecnicas, no como opcion general de perfilado RAW.",Qt::ToolTipRole);
        profileModel->addItem("Avanzado: tabla XYZ cLUT (-ax)","-ax");
        profileModel->setItemData(4,"XYZ cLUT. Genera una tabla de correccion en XYZ. Es una opcion avanzada con riesgo similar a Lab cLUT si hay pocos parches o una carta generica.",Qt::ToolTipRole);
        profileQuality->addItem("Low","l");
        profileQuality->setItemData(0,"Baja. Mas rapida; adecuada solo para pruebas.",Qt::ToolTipRole);
        profileQuality->addItem("Medium","m");
        profileQuality->setItemData(1,"Media. Equilibrio recomendado para perfiles de sesion.",Qt::ToolTipRole);
        profileQuality->addItem("High","h");
        profileQuality->setItemData(2,"Alta. Mayor coste de calculo; util cuando hay buena senal y validacion.",Qt::ToolTipRole);
        profileQuality->addItem("Ultra","u");
        profileQuality->setItemData(3,"Ultra. Coste alto; normalmente innecesaria con una ColorChecker 24.",Qt::ToolTipRole);
        profileModel->setToolTip(optionsHelp);
        form->addWidget(profileModel,11,1,1,2);
        form->addWidget(new QLabel("Calidad colprof"),12,0);
        profileQuality->setCurrentIndex(1);
        profileQuality->setToolTip("Precision de calculo de ArgyllCMS. Medium es el equilibrio recomendado.");
        form->addWidget(profileQuality,12,1,1,2);
        form->addWidget(new QLabel("Args extra colprof"),13,0);
        profileExtra->setPlaceholderText("Ejemplo: -D \"Perfil Camara Museo\"");
        profileExtra->setToolTip(optionsHelp);
        auto *arguments=new QWidget;
        auto *row=new QHBoxLayout(arguments);
        row->setContentsMargins(0,0,0,0);
        row->addWidget(profileExtra,1);
        row->addWidget(button("Recomendado",[this]{
            profileQuality->setCurrentIndex(1);
            profileModel->setCurrentIndex(0);
            profileExtra->setText("-u -R");
            profileChanged=true;
            applyProfile();
            statusBar()->showMessage("ArgyllCMS: preset recomendado aplicado");
        }));
        form->addWidget(arguments,13,1,1,2);
        form->addWidget(ui::info("Opciones ArgyllCMS",optionsHelp),14,0,1,3);
        auto changed=[this]{if(!updating)profileChanged=true;};
        for(auto *box:{profileModel,profileType,profileQuality})connect(box,&QComboBox::currentIndexChanged,this,changed);
        connect(profileExtra,&QLineEdit::textChanged,this,changed);
        connect(profileConfidence,&QDoubleSpinBox::valueChanged,this,changed);
        connect(profileFallback,&QCheckBox::toggled,this,changed);
        connect(profileFormat,&QComboBox::currentIndexChanged,this,[this,out]{
            if(updating)return;
            bool edited=out->isModified();
            out->setText(profileFilename(out->text()));out->setModified(edited);
        });
    }
    void updatePoints(){
        pointsLabel->setText(QString("Puntos: %1/4").arg(viewer->corners.size()));
        viewer->viewport()->update();
    }
    void saveDetection(QString file){
        require(loaded && !buildingICC && batchRow<0,"Selecciona primero una captura de carta.");
        require(viewer->corners.size()==4,"Marca exactamente 4 esquinas antes de guardar.");
        if(file.isEmpty()){
            const QString dir=activeDirs["profiles"].toString();
            const auto suggested=QDir(dir).filePath("manual_detections/"+QFileInfo(current).completeBaseName()+".manual_detection.json");
            file=QFileDialog::getSaveFileName(this,"Guardar deteccion manual",suggested,"JSON (*.json)");
        }
        if(file.isEmpty())return;
        rust::Vec<double> coords;
        for(auto p:viewer->corners){coords.push_back(p.x());coords.push_back(p.y());}
        auto options=profileSetup();
        editor.start_chart(bytes(file),{},std::move(coords),options,true);
        buildingICC=true;centralWidget()->setEnabled(false);menuBar()->setEnabled(false);
        statusBar()->showMessage("Guardando la detección manual…");timer.start();
    }
    void manualPanel(QVBoxLayout *content,QPushButton *generateICC){
        auto *group=new QGroupBox("Marcado manual de carta");
        auto *column=new QVBoxLayout(group);
        QList<QWidget*> tools;
        tools.append(button("Marcar en visor",[this]{
            require(loaded,"Selecciona primero una captura de carta.");
            viewer->arm(0);viewer->marking=true;viewer->corners.clear();updatePoints();
            if(refineSource())return;
            statusBar()->showMessage("Marca cuatro esquinas empezando por la superior izquierda.");
        }));
        tools.append(button("Limpiar puntos",[this]{chart->setCurrentIndex(0);viewer->corners.clear();updatePoints();}));
        tools.append(button("Guardar detección",[this]{saveDetection({});}));
        column->addWidget(new ui::ControlRows(tools));
        column->addWidget(pointsLabel);
        viewer->pointsChanged=[this]{updatePoints();};
        content->addWidget(group);
        content->addWidget(generateICC);
    }
    void profileResults(QVBoxLayout *content){
        content->addWidget(profileSummary);
        profileOutput->setReadOnly(true);
        profileOutput->setPlaceholderText("Resultado JSON de la generación de perfil");
        profileOutput->setMaximumHeight(170);
        content->addWidget(profileOutput);
    }
