    void compareGamuts(){
        QDialog dialog(this);
        dialog.setWindowTitle("Gamut 3D · Comparar perfiles");
        auto *layout=new QVBoxLayout(&dialog);
        auto *row=new QHBoxLayout;
        auto selector=[&](QString title,int first){
            auto *box=new QComboBox;
            box->setMinimumWidth(150);
            box->setMaximumWidth(245);
            for(auto key:QStringList{"sRGB","Adobe RGB","ProPhoto RGB"})box->addItem(key,key);
            for(int i=0;i<iccFiles->count();i++){
                auto path=iccFiles->itemData(i).toString();
                if(QFileInfo(path).isFile())box->addItem(iccFiles->itemText(i),path);
            }
            box->addItem("Monitor","monitor");
            box->setCurrentIndex(first);
            auto *pick=new QPushButton("ICC…");
            connect(pick,&QPushButton::clicked,&dialog,[&,box]{
                auto path=QFileDialog::getOpenFileName(&dialog,"Perfil personalizado",{},"ICC (*.icc *.icm)");
                if(!path.isEmpty()){box->addItem(QFileInfo(path).fileName(),path);box->setCurrentIndex(box->count()-1);}
            });
            row->addWidget(new QLabel(title));row->addWidget(box,1);row->addWidget(pick);
            return box;
        };
        auto *a=selector("Perfil A",1);
        auto *b=selector("Perfil B",0);
        auto *swap=new QPushButton("A ⇄ B");row->addWidget(swap);
        auto *mode=new QComboBox;mode->setObjectName("gamutMode");mode->addItems({"Lab 3D","Lab 2D"});row->addWidget(mode);
        layout->addLayout(row);
        auto *summaryText=ui::note("");summaryText->setObjectName("gamutStatus");layout->addWidget(summaryText);
        auto *area=new QHBoxLayout;
        auto *plot=new GamutPlot;area->addWidget(plot,1);
        auto *side=new QWidget;auto *scale=new QVBoxLayout(side);
        auto *slider=new QSlider(Qt::Vertical);slider->setRange(0,100);slider->setValue(50);
        auto *value=new QLabel("L* 50");scale->addWidget(value);scale->addWidget(slider,1,Qt::AlignHCenter);
        side->hide();area->addWidget(side);layout->addLayout(area,1);
        auto *foot=ui::note("A · malla azul    B · sólido naranja    Arrastre para girar. Los porcentajes se refieren a muestras de la superficie.");
        layout->addWidget(foot);
        auto *buttons=new QDialogButtonBox(QDialogButtonBox::Close);
        connect(buttons,&QDialogButtonBox::rejected,&dialog,&QDialog::reject);
        layout->addWidget(buttons);
        auto refreshPair=[&]{
            auto source=[](QComboBox *box){
                auto key=box->currentData().toString();
                if(key!="monitor")return key;
                return text(active_monitor());
            };
            try{
                auto data=QJsonDocument::fromJson(text(gamut_pair(bytes(source(a)),bytes(source(b)))).toUtf8()).object();
                const auto n=data["wire"].toArray().size();require(n>0,"Sin muestras");
                auto count=data["inside"].toArray();
                auto status=QString("A dentro de B · %1 %    B dentro de A · %2 %    %3 puntos por perfil")
                    .arg(count[0].toInt()*100./n,0,'f',1).arg(count[1].toInt()*100./n,0,'f',1).arg(n);
                if(data["extreme"].toBool())status+="    Aviso · coordenadas Lab extremas";
                summaryText->setText(status);plot->load(data);
            }catch(const std::exception &e){summaryText->setText(QString::fromUtf8(e.what()));plot->load({});}
        };
        for(auto *box:{a,b})connect(box,&QComboBox::currentIndexChanged,&dialog,refreshPair);
        connect(swap,&QPushButton::clicked,&dialog,[&]{
            auto exchange=[](QComboBox *out,const QString &key,const QString &label){
                if(out->findData(key)<0)out->addItem(label,key);
                out->setCurrentIndex(out->findData(key));
            };
            QSignalBlocker guardA(a),guardB(b);
            auto key=a->currentData().toString(),label=a->currentText();
            exchange(a,b->currentData().toString(),b->currentText());exchange(b,key,label);refreshPair();
        });
        connect(mode,&QComboBox::currentIndexChanged,&dialog,[&](int index){
            plot->slice=index==1;side->setVisible(plot->slice);plot->update();
            foot->setText(index?"A · contorno azul    B · contorno naranja    Deslice L* para cambiar el corte.":"A · malla azul    B · sólido naranja    Arrastre para girar. Los porcentajes se refieren a muestras de la superficie.");
        });
        connect(slider,&QSlider::valueChanged,&dialog,[&](int level){
            value->setText(QString("L* %1").arg(level));plot->lightness=level;plot->update();
        });
        refreshPair();dialog.resize(930,700);dialog.exec();
    }
