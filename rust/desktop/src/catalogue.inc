    const QString builtInReference="colorchecker24_colorchecker2005_d50.json";
    QLineEdit *referencePath=new QLineEdit(builtInReference);
    QComboBox *referenceList=new QComboBox;
    QLabel *referenceNote=ui::note<ui::ProfileNote>("","color:#d1fae5;");
    void validateReference(){
        try{
            auto path=referencePath->text();
            require(!path.isEmpty(),"Referencia de carta no configurada");
            referenceNote->setText(text(chart_reference(bytes(path==builtInReference?QString():path))));
            referenceNote->setStyleSheet("font-size:12px;color:#d1fae5;");
        }catch(const std::exception &e){
            referenceNote->setText("Referencia no válida: "+QString::fromUtf8(e.what()));
            referenceNote->setStyleSheet("font-size:12px;color:#fca5a5;");
        }
    }
    void listReferences(){
        QSignalBlocker guard(referenceList);
        referenceList->clear();
        referenceList->addItem("Incluida: ColorChecker 24 / ColorChecker 2005 / D50",builtInReference);
        auto folder=activeDirs["references"].toString();
        if(folder.isEmpty()&&!session.root->text().isEmpty())
            folder=QDir(session.root->text()).filePath("00_configuraciones/references");
        if(!folder.isEmpty()){
            QDir dir(folder);
            for(auto file:dir.entryInfoList({"*.json"},QDir::Files|QDir::NoSymLinks)){
                auto path=QDir::toNativeSeparators(file.absoluteFilePath());
                try{
                    auto label=text(chart_reference(bytes(path))).section(" | ",0,0);
                    referenceList->addItem("Sesión: "+label,path);
                }catch(const std::exception &){continue;}
            }
        }
        auto current=referencePath->text();
        int i=referenceList->findData(current);
        if(i<0&&!current.isEmpty()){
            i=referenceList->count();referenceList->addItem(QFileInfo(current).fileName(),current);
        }
        referenceList->setCurrentIndex(std::max(i,0));validateReference();
    }
    static QJsonArray referenceLab(QTableWidget *table,int row){
        QJsonArray values;
        for(int j=3;j<6;++j){
            auto *item=table->item(row,j);
            bool ok=false;
            auto v=item?item->text().trimmed().replace(',','.').toDouble(&ok):0.;
            require(ok&&std::isfinite(v),"Cada parche requiere tres coordenadas Lab numéricas");
            values.append(v);
        }
        return values;
    }
    static void updateSwatch(QTableWidget *table,int row){
        QSignalBlocker guard(table);
        auto *item=table->item(row,0);if(!item)return;
        QColor color=Qt::black;
        try{
            auto lab=referenceLab(table,row);
            color=QColor::fromRgb(swatch(lab[0].toDouble(),lab[1].toDouble(),lab[2].toDouble()));
        }catch(const std::exception &){}
        item->setBackground(color);item->setToolTip("Vista previa sRGB: "+color.name());
    }
    static void addPatch(QTableWidget *table,QJsonObject patch){
        QSignalBlocker guard(table);
        int row=table->rowCount();table->insertRow(row);
        auto lab=patch["reference_lab"].toArray();
        auto id=patch["patch_id"].toString();
        if(id.isEmpty())id=QString("P%1").arg(row+1,2,10,QChar('0'));
        QStringList cells{"",id,patch["patch_name"].toString()};
        for(int j=0;j<3;++j)cells<<QString::number(lab.at(j).toDouble(j?0.:50.),'f',4);
        for(int j=0;j<6;++j){
            auto *item=new QTableWidgetItem(cells.at(j));
            if(!j)item->setFlags(Qt::ItemIsSelectable|Qt::ItemIsEnabled);
            if(j>=3)item->setTextAlignment(Qt::AlignRight|Qt::AlignVCenter);
            table->setItem(row,j,item);
        }
        updateSwatch(table,row);
    }
    void saveReference(QJsonObject request,bool importing){
        request["root"]=session.root->text();
        auto saved=text(editor.save_catalogue(QJsonDocument(request).toJson(QJsonDocument::Compact).toStdString()));
        referencePath->setText(saved);listReferences();
        statusBar()->showMessage(QString(importing?"Referencia de carta importada: ":"Referencia de carta guardada: ")+saved);
    }
    void editReference(bool create){
        auto path=referencePath->text();
        if(path==builtInReference)path.clear();
        QJsonObject request;
        try{request=QJsonDocument::fromJson(text(catalogue(bytes(path))).toUtf8()).object();}
        catch(const std::exception &){
            if(!create)throw;
            QJsonArray patches;
            for(int i=0;i<24;++i)patches.append(QJsonObject{});
            request["document"]=QJsonObject{{"chart_name","Carta personalizada"},{"patches",patches}};
        }
        auto doc=request["document"].toObject();
        if(!create)request["target"]=path;
        QDialog dialog(this);
        dialog.setWindowTitle("Editar referencia de carta");dialog.resize(940,700);
        auto *layout=new QVBoxLayout(&dialog);
        auto *form=new QGridLayout;
        QStringList labels{"Carta","Versión","Fuente","Iluminante","Observador"};
        QStringList keys{"chart_name","chart_version","reference_source","illuminant","observer"};
        QStringList defaults{"Carta personalizada","personalizada","Medición personalizada introducida en ProbRAW","D50","2"};
        if(create){
            doc["chart_version"]=doc["chart_version"].toString("personalizada")+" personalizada";
            doc["reference_source"]=defaults[2];
        }else if(doc["reference_source"].toString().isEmpty())doc["reference_source"]=doc["source"];
        QList<QLineEdit*> fields;
        for(int i=0;i<5;++i){
            int r=i<2?0:i==2?1:2,c=(i==1||i==4)?2:0;
            auto *field=new QLineEdit(doc[keys.at(i)].toString(defaults.at(i)));
            field->setObjectName(keys.at(i));fields.append(field);
            form->addWidget(new QLabel(labels.at(i)),r,c);form->addWidget(field,r,c+1,1,i==2?3:1);
        }
        form->setColumnStretch(1,1);form->setColumnStretch(3,1);layout->addLayout(form);
        auto *table=new QTableWidget(0,6);table->setObjectName("referenceTable");
        table->setHorizontalHeaderLabels({"Color","Parche","Nombre","L*","a*","b*"});
        table->setSelectionBehavior(QAbstractItemView::SelectRows);
        table->setAlternatingRowColors(true);table->verticalHeader()->hide();
        auto *header=table->horizontalHeader();
        header->setSectionResizeMode(QHeaderView::ResizeToContents);
        header->setSectionResizeMode(0,QHeaderView::Fixed);header->resizeSection(0,58);
        header->setSectionResizeMode(2,QHeaderView::Stretch);
        for(auto item:doc["patches"].toArray())addPatch(table,item.toObject());
        connect(table,&QTableWidget::itemChanged,&dialog,[table](QTableWidgetItem *item){
            if(item->column()>=3)updateSwatch(table,item->row());
        });
        layout->addWidget(table,1);
        auto *actions=new QHBoxLayout;
        actions->addWidget(button("Añadir parche",[table]{addPatch(table,{});}));
        actions->addWidget(button("Eliminar selección",[table]{
            auto rows=table->selectionModel()->selectedRows();
            std::sort(rows.begin(),rows.end(),[](auto a,auto b){return a.row()>b.row();});
            for(auto r:rows)table->removeRow(r.row());
        }));
        actions->addStretch();layout->addLayout(actions);
        auto *buttons=new QDialogButtonBox(QDialogButtonBox::Save|QDialogButtonBox::Cancel);
        layout->addWidget(buttons);
        connect(buttons,&QDialogButtonBox::rejected,&dialog,&QDialog::reject);
        connect(buttons,&QDialogButtonBox::accepted,&dialog,[&]{
            try{
                QJsonObject result;
                for(int i=0;i<keys.size();++i){
                    auto v=fields.at(i)->text().trimmed();result[keys.at(i)]=v.isEmpty()?defaults.at(i):v;
                }
                result["patch_order"]=doc["patch_order"].toString("row-major, top-left to bottom-right");
                QJsonArray patches;
                for(int r=0;r<table->rowCount();++r){
                    auto lab=referenceLab(table,r);
                    for(int i=0;i<3;++i)lab[i]=QString::number(lab[i].toDouble(),'f',4).toDouble();
                    patches.append(QJsonObject{{"patch_id",table->item(r,1)->text().trimmed()},
                        {"patch_name",table->item(r,2)->text().trimmed()},{"reference_lab",lab}});
                }
                result["patches"]=patches;request["document"]=result;
                saveReference(request,false);dialog.accept();
            }catch(const std::exception &e){QMessageBox::warning(&dialog,"Referencia no válida",QString::fromUtf8(e.what()));}
        });
        dialog.exec();
    }
