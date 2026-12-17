    {
        right->setCurrentIndex(1);
        auto &panel=colors.tonePanel;
        auto initial=visualSettings();
        auto recipeEv=editor.settings().exposure;
        colors.ev->setValue(-37);
        settle();
        require(visualSettings()["brightness_ev"].toDouble()==-.37 && editor.settings().exposure==recipeEv,
                "La exposición de la receta debe ser independiente");
        panel.channel->setCurrentIndex(1);
        panel.preset->setCurrentIndex(1);
        panel.black->setValue(40);
        panel.white->setValue(930);
        settle();
        require(!colors.advanced->isChecked() && panel.graph->active=="red"
            && visualSettings()["tone_curve_channel_points"].toObject()["red"].toArray().size()==5
            && visualSettings()["tone_curve_black_point"].toDouble()==.04
            && visualSettings()["tone_curve_white_point"].toDouble()==.93,"Preparación de curva desactivada");
        colors.advanced->click();
        settle();
        require(visualSettings()["tone_curve_enabled"].toBool(),"Activar curva");
        panel.channel->setCurrentIndex(3);
        auto *plot=panel.graph;
        require(plot->curves["blue"].toArray().size()==2 && panel.preset->currentData().toString()=="linear",
                "El canal sin ajustes debe conservar los extremos");
        auto send=[&](QEvent::Type type,QPointF pos,Qt::MouseButton button,Qt::MouseButtons held){
            QMouseEvent event(type,pos,pos,pos,button,held,Qt::NoModifier);
            QApplication::sendEvent(plot,&event);
        };
        const auto beforeDrag=visualSettings();
        const auto beforeImage=viewer->result().copy();
        auto waitPreview=[&]{
            QEventLoop loop;
            QTimer::singleShot(150,&loop,&QEventLoop::quit);
            loop.exec();
            settle();
            require(previewingTone && viewer->result()!=beforeImage && visualSettings()==beforeDrag,
                "Previsualización de arrastre sin guardar el cambio");
        };
        auto from=plot->point(.36,.43),to=plot->point(.41,.57);
        send(QEvent::MouseButtonPress,from,Qt::LeftButton,Qt::LeftButton);
        send(QEvent::MouseMove,to,Qt::NoButton,Qt::LeftButton);
        waitPreview();
        send(QEvent::MouseButtonRelease,to,Qt::LeftButton,Qt::NoButton);
        settle();
        auto saved=visualSettings()["tone_curve_channel_points"].toObject();

        require(saved["red"].toArray().size()==5 && saved["blue"].toArray().size()==3
                && std::abs(saved["blue"].toArray().at(1).toArray().at(1).toDouble()-.57)<.001
                && panel.preset->currentData().toString()=="custom","Editar punto de curva");
        history(false);settle();
        require(!previewingTone && visualSettings()==beforeDrag && viewer->result()==beforeImage,
                "Un solo deshacer debe revertir el arrastre");
        history(true);settle();
        require(visualSettings()["tone_curve_channel_points"].toObject()==saved,"Rehacer arrastre");
        send(QEvent::MouseButtonPress,to,Qt::RightButton,Qt::RightButton);
        send(QEvent::MouseButtonRelease,to,Qt::RightButton,Qt::NoButton);
        settle();
        require(visualSettings()["tone_curve_channel_points"].toObject()["blue"].toArray().size()==2,"Eliminar punto");
        const auto beforeRange=visualSettings();
        const auto rangeImage=viewer->result().copy();
        panel.black->setSliderDown(true);
        panel.black->setValue(120);
        QApplication::processEvents();
        settle();
        require(previewingTone && viewer->result()!=rangeImage && visualSettings()==beforeRange,
                "Previsualización de límite de entrada");
        panel.black->setSliderDown(false);
        settle();
        require(!previewingTone && visualSettings()["tone_curve_black_point"].toDouble()==.12,"Confirmar límite");
        history(false);settle();
        require(visualSettings()==beforeRange,"Deshacer límite");
        panel.channel->setCurrentIndex(1);
        require(panel.preset->currentData().toString()=="soft_contrast","Recuperar curva roja");
        panel.black->setValue(950);
        require(panel.black->value()==920,"Límites de entrada");
        panel.resetCurve->click();
        settle();
        require(!colors.advanced->isChecked() && panel.black->value()==0 && panel.white->value()==1000
                && colors.ev->value()==-37 && panel.graph->active=="luminance","Restablecer solo la curva");
        panel.resetTone->click();
        settle();
        require(colors.ev->value()==0 && editor.settings().exposure==recipeEv,"Restablecer tono");
        setVisual(initial);
        settle();
        measured["tone"]=QJsonObject{{"recipe_unchanged",true},{"red_points",5},{"blue_points",3},
                                     {"preview_drag",true},{"preview_range",true},{"single_undo",true},
                                     {"blue_after_remove",2},{"range",QJsonArray{.04,.93}},{"reset",true}};
    }
    require(batchAdjust->isChecked() && batchAdjust->isEnabled(), "El lote parte con ajustes activos");
    setGeometry(QJsonObject{{"crop_normalized",QJsonArray{0.,0.,.5,1.}},{"rotation_degrees",0.}});
    settle();
    const auto edits=qEnvironmentVariable("QA_BATCH_EDITS");
    require(edits=="on" || edits=="off","Modo de lote desconocido");
    if(edits=="off")batchAdjust->click();
    require(batchAdjust->isChecked()==(edits=="on"),"No se pudo cambiar el modo del lote");
