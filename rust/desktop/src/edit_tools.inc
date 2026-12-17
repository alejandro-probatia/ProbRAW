    // Coordinates are in image space, regardless of zoom, monitor or pan.
    QJsonObject visualSettings() const {
        return QJsonDocument::fromJson(text(editor.photo_state()).toUtf8()).object()["render"].toObject();
    }
    void setVisual(QJsonObject state,bool sharp=false){
        require(loaded && !editor.decoding(),"Seleccione una imagen.");
        editor.set_block(sharp,bytes(QString::fromUtf8(QJsonDocument(state).toJson(QJsonDocument::Compact))));
        restorePhoto();
        autosave.start();
        refresh();
    }
    void setGeometry(QJsonObject g){
        auto state=visualSettings();
        state["geometry"]=g;
        require(loaded && !editor.decoding(),"Seleccione una imagen.");
        editor.set_block(false,bytes(QString::fromUtf8(QJsonDocument(state).toJson(QJsonDocument::Compact))));
        // Geometry only changes the viewport. Keep the rendered pixels, histogram
        // and time of the last actual colour adjustment.
        viewer->geometryState(g);
        viewer->showDisplayScale();
        autosave.start();
    }
    void rotateImage(double degrees){
        auto g=visualSettings()["geometry"].toObject();
        g["rotation_degrees"]=std::remainder(g["rotation_degrees"].toDouble()+degrees,360.);
        setGeometry(g);
        if(files->currentItem())files->setFocus(Qt::OtherFocusReason);
    }
    void clearGeometry(bool rotation){
        auto g=visualSettings()["geometry"].toObject();
        if(rotation)g["rotation_degrees"]=0.;
        else{g["crop_rect"]=QJsonValue::Null;g["crop_normalized"]=QJsonValue::Null;}
        setGeometry(g);
    }
    void tool(int id){
        require(loaded&&!editor.decoding()&&!colorimetric.isNull(),"Abra una imagen antes de seleccionar una zona.");
        viewer->arm(id);
        if(id && refineSource())return;
        if(id!=9)viewer->setFocus();
        statusBar()->showMessage((id==9||id==14)?"Pulse sobre un píxel de la imagen. Esc cancela.":"Arrastre sobre la imagen para marcar la zona o recta. Esc cancela.");
    }
    void refreshWhite(bool interactive=true){
        {
            // Updating white controls does not change the viewport or its zoom.
            QScopedValueRollback<bool> guard(updating,true);
            const auto render=visualSettings();
            colors.readWhite(render);
            colors.sliders.read(render);
        }
        autosave.start();
        refreshColor(interactive);
    }
    void pickWhite(const QPointF &point){
        try {
            const auto reading=editor.pick_white(point.x(),point.y(),panelControls());
            colors.sampleLabel->setText(text(reading.label));
            viewer->arm(0);
            refreshWhite(false);
            statusBar()->showMessage(text(reading.status),8000);
        }catch(const std::exception &err){
            const auto reason=QString::fromUtf8(err.what());
            QMessageBox::information(this,"Punto neutro",reason);
            statusBar()->showMessage(reason,8000);
        }
    }
    void region(int id,QPointF a,QPointF b){
        require(loaded&&!colorimetric.isNull(),"Abra una fotografía.");
        if(id==9){readSamples(true,a);return;}
        if(id==14){pickWhite(a);return;}
        if(id==15){
            const auto rect=QRectF(a,b).normalized();
            // The reference rounds x, y, width and height independently,
            // with ties to even. Enclosing both endpoints expands the ROI.
            const auto rounded=[](double v){return int(std::nearbyint(v));};
            edgeRoi=QRect(rounded(rect.x()),rounded(rect.y()),rounded(rect.width()),rounded(rect.height()))
                .intersected(colorimetric.rect());
            measuredPath=current;
            syncEdge();
            measureEdge(true);
            return;
        }
        auto g=visualSettings()["geometry"].toObject();
        if(id==8){
            QRect r=QRectF(a,b).normalized().toAlignedRect().intersected(colorimetric.rect());
            require(r.width()>1&&r.height()>1,"Seleccione un recorte mayor.");
            double w=colorimetric.width(),h=colorimetric.height();
            g["crop_rect"]=QJsonArray{r.x(),r.y(),r.width(),r.height()};
            g["crop_normalized"]=QJsonArray{r.x()/w,r.y()/h,r.width()/w,r.height()/h};
        }else{
            require(QLineF(a,b).length()>3,"Marque una línea más larga.");
            auto angle=std::atan2(b.y()-a.y(),b.x()-a.x())*180./std::acos(-1.);
            // Drag endpoints are in unrotated image coordinates. Apply
            // the smallest correction to the line currently on screen.
            const double current=g["rotation_degrees"].toDouble();
            const double delta=std::remainder((id==11?90.:0.)-angle-current,180.);
            g["rotation_degrees"]=std::remainder(current+delta,360.);
        }
        setGeometry(g);
    }

    void editCurve(){
        require(loaded,"Seleccione una imagen.");
        auto settings=visualSettings();
        auto curves=settings["tone_curve_channel_points"].toObject();
        QDialog dialog(this);
        dialog.setWindowTitle("Curva tonal avanzada");
        auto *layout=new QVBoxLayout(&dialog);
        layout->addWidget(new QLabel("Puntos interiores de la curva. Los extremos quedan fijados en 0 y 1."));
        auto *tabs=new QTabWidget;
        layout->addWidget(tabs);
        const QStringList keys{"luminance","red","green","blue"};
        QList<QTableWidget*> tables;
        for(int n=0;n<keys.size();++n){
            auto pairs=curves[keys[n]].toArray();
            if(!n && pairs.isEmpty())pairs=settings["tone_curve_points"].toArray();
            auto *t=new QTableWidget(0,2);
            tables.append(t);
            t->setHorizontalHeaderLabels({"Entrada","Salida"});
            t->horizontalHeader()->setSectionResizeMode(QHeaderView::Stretch);
            tabs->addTab(t,QStringList{"Luminancia","Rojo","Verde","Azul"}[n]);
            for(auto v:pairs){
                const auto p=v.toArray();
                if(p.size()!=2 || p[0].toDouble()<=0. || p[0].toDouble()>=1.)continue;
                int row=t->rowCount();t->insertRow(row);
                for(int j=0;j<2;++j)t->setItem(row,j,new QTableWidgetItem(QString::number(p[j].toDouble(),'g',10)));
            }
            t->setRowCount(t->rowCount()+6);
        }
        auto *buttons=new QDialogButtonBox(QDialogButtonBox::Ok|QDialogButtonBox::Cancel);
        layout->addWidget(buttons);
        connect(buttons,&QDialogButtonBox::rejected,&dialog,&QDialog::reject);
        connect(buttons,&QDialogButtonBox::accepted,&dialog,[&]{
            for(int n=0;n<keys.size();++n){
                auto *t=tables[n];
                QJsonArray pairs;
                pairs.append(QJsonArray{0.,0.});
                double last=0.,height=0.;
                for(int r=0;r<t->rowCount();++r){
                    auto entry=[&](int c){return t->item(r,c)?t->item(r,c)->text().trimmed().replace(',','.'):QString();};
                    if(entry(0).isEmpty()&&entry(1).isEmpty())continue;
                    bool valid=false,second=false;
                    auto x=entry(0).toDouble(&valid),y=entry(1).toDouble(&second);
                    if(!valid||!second||!(x>last&&x<1.&&y>=height&&y<=1.)){
                        tabs->setCurrentIndex(n);t->setCurrentCell(r,0);
                        QMessageBox::warning(&dialog,"Curva","Use entradas crecientes entre 0 y 1 y salidas que no disminuyan.");
                        return;
                    }
                    pairs.append(QJsonArray{x,y});last=x;height=y;
                }
                pairs.append(QJsonArray{1.,1.});curves[keys[n]]=pairs;
            }
            dialog.accept();
        });
        if(dialog.exec()!=QDialog::Accepted)return;
        settings["tone_curve_channel_points"]=curves;
        settings["tone_curve_points"]=curves["luminance"];
        QJsonObject ids;
        for(const auto &key:keys)ids[key]=curves[key].toArray().size()>2?"custom":"linear";
        settings["tone_curve_channel_presets"]=ids;
        settings["tone_curve_preset"]=ids[settings["tone_curve_channel"].toString("luminance")];
        settings["tone_curve_enabled"]=true;
        setVisual(settings);
    }
