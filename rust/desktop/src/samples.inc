    QTabWidget *analysisTabs=new QTabWidget;
    QTableWidget *sampleTable=new SampleTable,*groupTable=new SampleTable;
    QComboBox *matrix=new QComboBox,*sampleView=new QComboBox,*activeGroup=new QComboBox,*groupRef=new QComboBox;
    QComboBox *gamutA=new QComboBox,*gamutB=new QComboBox;
    QStackedWidget *sampleStack=new QStackedWidget;
    QPushButton *picker=new QPushButton("Cuentagotas Lab");
    QToolButton *pickerIcon=new QToolButton,*precision=new QToolButton;
    QLabel *sampleLabel=ui::note("Color Lab: sin muestra"),*gamutStatus=ui::note("");
    QVBoxLayout *cards=nullptr;
    SamplePlot *samplePlot=new SamplePlot;
    GamutPlot *gamutPreview=new GamutPlot;
    QJsonObject sampleModel;
    QTimer sampleDelay;
    bool sampling=false,addingSample=false,sampleWidths=false;
    void sampleList(){
        tabs->setCurrentIndex(1);left->setCurrentIndex(1);analysisTabs->setCurrentIndex(3);
    }
    QString pickerHint() const {return tr("Cuentagotas Lab activo: haz clic sobre la imagen");}
    void togglePicker(bool enabled){
        if(!enabled || !loaded || colorimetric.isNull()){
            viewer->arm(0);
            picker->setChecked(false);
            pickerIcon->setChecked(false);
            if(enabled)QMessageBox::information(this,tr("Info"),tr("Carga primero una imagen en el visor."));
            else statusBar()->showMessage(tr("Cuentagotas Lab desactivado"));
            return;
        }
        analysisTabs->setCurrentIndex(3);tool(9);
        if(editor.full_detail()){initialFrame=true;refresh();}
        statusBar()->showMessage(pickerHint());
    }
    int selectedSample() const {
        auto *selection=sampleTable->selectionModel();
        const auto current=sampleTable->currentIndex();
        if(current.isValid() && selection->isRowSelected(current.row(),QModelIndex()))return current.row();
        const auto rows=selection->selectedRows();
        return rows.isEmpty()?-1:rows.first().row();
    }
    void selectSample(int row){
        if(row<0||row>=sampleTable->rowCount())return;
        // "Ver" always selects exactly this reading, even if the user
        // selected several table rows before switching to cards.
        sampleTable->setCurrentCell(row,0,QItemSelectionModel::ClearAndSelect|QItemSelectionModel::Rows);
        sampleTable->scrollToItem(sampleTable->item(row,0),QAbstractItemView::PositionAtCenter);
        syncMarkers();
    }
    void sampleMarker(int row){
        auto rows=sampleModel["data"].toObject()["samples"].toArray();
        if(row<0||row>=rows.size()){
            statusBar()->showMessage(tr("Selecciona una muestra para cambiar el color del marcador"));
            return;
        }
        selectSample(row);
        auto c=QColorDialog::getColor(QColor(rows.at(row).toObject()["marker_color"].toString()),this,tr("Color del marcador"));
        if(c.isValid())editSample("marker",row,c.name());
    }
    QWidget *addCard(int i,QJsonArray cells,QJsonObject item,QWidget *previous){
        auto *frame=new QFrame;frame->setFrameShape(QFrame::StyledPanel);
        frame->setStyleSheet("QFrame{background:#262626;border:1px solid #4a4a4a;border-radius:6px;}"
            "QLabel{border:none;background:transparent;} QToolButton{border:1px solid #5a5a5a;border-radius:4px;padding:2px 7px;}"
            "QToolButton:hover{border-color:#7dd3fc;}");
        auto *grid=new QGridLayout(frame);
        grid->setContentsMargins(7,6,7,6);grid->setHorizontalSpacing(8);grid->setVerticalSpacing(2);
        auto cell=[&](int n){return cells.at(n).toString();};
        auto label=[&](QString value,int row,int column,int span,QString style="color:#d8d8d8;"){
            auto *l=new SampleText(value);
            l->setStyleSheet(style);
            grid->addWidget(l,row,column,1,span);
        };
        auto *swatch=new QToolButton;swatch->setText(cell(0));swatch->setMinimumSize(28,28);
        swatch->setStyleSheet(QString("background:%1;color:%2;border:1px solid #e6e6e6;border-radius:4px;padding:0;font-weight:700;")
            .arg(QColor(item["marker_color"].toString()).name(),QColor(item["marker_text_color"].toString()).name()));
        grid->addWidget(swatch,0,0,1,1,Qt::AlignCenter);
        label(cell(0)+" - "+cell(2),0,1,2,"color:#f7f7f7;font-weight:700;");
        label(QString("%1 | x=%2, y=%3 | %4 (%5 px)").arg(cell(1)).arg(item["x"].toInt()).arg(item["y"].toInt()).arg(cell(5)).arg(item["count"].toInt()),1,0,3,"color:#d4d4d4;");
        label("RGB "+cell(6)+" | Lab "+cell(7)+" | C* "+cell(8),2,0,4);
        label(cell(6)=="pendiente"?"Lectura pendiente de recalculo a tamano real | Sin valores colorimetricos actuales":
            "DE76 ref "+cell(12)+" | DE00 ref "+cell(13)+" | DC* ref "+cell(14)+" | "+item["label_a"].toString()+": "+cell(9)+" | "+item["label_b"].toString()+": "+cell(10)+" | comun: "+cell(11),3,0,4);
        if(!cell(3).trimmed().isEmpty())label(cell(3).trimmed(),4,0,4,"color:#a6a6a6;");
        auto *view=new QToolButton,*color=new QToolButton;view->setText("Ver");color->setText("Color");
        view->setToolTip("Seleccionar muestra en la imagen");
        connect(view,&QToolButton::clicked,this,[this,i]{selectSample(i);});
        for(auto *b:{color,swatch}){
            b->setToolTip("Cambiar color del marcador");
            connect(b,&QToolButton::clicked,this,[this,i]{attempt([&]{sampleMarker(i);});});
        }
        grid->addWidget(view,0,3);grid->addWidget(color,1,3);
        grid->setColumnStretch(1,1);
        cards->addWidget(frame);
        // Cards are rebuilt after each edit. Insert their actions at the
        // stack's place in the tab chain instead of after the window footer.
        for(auto *control:{swatch,view,color}){
            control->setFocusPolicy(Qt::StrongFocus);
            QWidget::setTabOrder(previous,control);
            previous=control;
        }
        return previous;
    }
    void syncMarkers(){
        for(auto *v:{viewer,before}){
            v->markers=sampleModel["data"].toObject()["samples"].toArray();
            v->selectedMarker=selectedSample();v->viewport()->update();
        }
    }
    static bool pendingReadings(const QJsonObject &model){
        const auto rows=model["data"].toObject()["samples"].toArray();
        return std::any_of(rows.cbegin(),rows.cend(),[](const QJsonValue &r){
            return r.toObject()["reading_status"].toString().trimmed().compare("ok",Qt::CaseInsensitive)!=0;
        });
    }
    void showPendingSamples(){
        if(!sampleTable->rowCount() || pendingReadings(sampleModel))return;
        const auto next=text(editor.sample_state());
        if(!pendingReadings(QJsonDocument::fromJson(next.toUtf8()).object()))return;
        displaySamples(next);
        sampleLabel->setText(tr("Color Lab: muestras pendientes de recalculo"));
    }
    void displaySamples(const QString &result,const QString &operation={}){
        sampleModel=QJsonDocument::fromJson(result.toUtf8()).object();
        auto data=sampleModel["data"].toObject();
        auto rows=data["samples"].toArray();
        samplePlot->setData(data);
        // A change of reference or membership changes the comparison for
        // every sample. Use the same freshly computed Rust result everywhere.
        const bool pendingValues=pendingReadings(sampleModel);
        const bool keepReading=!rows.isEmpty()&&sampleTable->rowCount()==rows.size()&&
            (operation=="name"||operation=="note"||operation=="marker"||
             operation=="active_group"||operation=="new");
        if(!keepReading){
            const auto reference=data["group_reference"].toString();
            const auto provenance=pendingValues?tr("Lecturas pendientes de recálculo"):
                rows.isEmpty()?QString():tr("Última lectura con referencia %1").arg(reference);
            sampleLabel->setText(sampleModel["message"].toString());
            sampleLabel->setToolTip(provenance);
            const auto shortcut=QKeySequence(QKeySequence::Refresh).toString(QKeySequence::NativeText);
            for(int j=12;j<15;++j)sampleTable->horizontalHeaderItem(j)->setToolTip(
                provenance+tr(" · Actualizar diferencias en la tabla (%1)").arg(shortcut));
        }
        bool precise=!pendingValues&&!rows.isEmpty()&&rows.last().toObject()["profile_generated_by_app"].toBool();
        precision->setToolTip(precise?rows.last().toObject()["profile_precision_note"].toString():sampleModel["warning"].toString());
        precision->setStyleSheet(precise?"QToolButton{border:1px solid #86efac;border-radius:11px;color:#bbf7d0;background:#123524;font-weight:700;padding:0;}QToolButton:hover{background:#047857;color:#ffffff;}":
            "QToolButton{border:1px solid #fbbf24;border-radius:11px;color:#fde68a;background:#3a2a12;font-weight:700;padding:0;}QToolButton:hover{background:#b45309;color:#ffffff;}");
        for(auto *box:{activeGroup,groupRef}){
            QSignalBlocker guard(box);
            box->clear();
            for(auto g:data["groups"].toArray())box->addItem(g.toString(),g.toString());
            box->setCurrentText(data[box==groupRef?"group_reference":"active_group"].toString());
            box->setToolTip(Qt::mightBeRichText(box->currentText())?Qt::convertFromPlainText(box->currentText()):box->currentText());
        }
        const bool keepCards=keepReading&&(operation=="active_group"||operation=="new");
        if(!keepCards)while(auto *child=cards->takeAt(0)){
            if(auto *w=child->widget()){w->hide();w->deleteLater();}
            delete child;
        }
        QWidget *previous=precision;
        for(auto *t:{sampleTable,groupTable}){
            bool summary=t==groupTable;
            QSignalBlocker guard(t);
            auto table=sampleModel[summary?"summary":"table"].toArray();
            if(!summary && (operation=="delete" || operation=="clear" || table.size()<t->rowCount())){
                // A surviving row might now occupy the old index. A repeated
                // shortcut must not silently delete that different reading.
                t->clearSelection();
                t->setCurrentCell(-1,-1);
            }
            t->setRowCount(table.size());
            for(int i=0;i<table.size();++i){
                auto cells=table.at(i).toArray();
                if(!summary&&!keepCards)previous=addCard(i,cells,rows.at(i).toObject(),previous);
                for(int j=0;j<cells.size();++j){
                    auto *item=t->item(i,j);
                    if(!item){item=new QTableWidgetItem;t->setItem(i,j,item);}
                    item->setText(cells.at(j).toString());
                    auto align=summary?(j==0||j==2||j==3):(j==1||j==2||j==3||j==6||j==7);
                    item->setTextAlignment(align?Qt::AlignLeft|Qt::AlignVCenter:Qt::AlignCenter);
                    auto flags=Qt::ItemIsSelectable|Qt::ItemIsEnabled;
                    if(!summary&&j>=1&&j<=3)flags|=Qt::ItemIsEditable;
                    item->setFlags(flags);
                    if(summary){
                        const bool reference=cells.at(0)==data["group_reference"];
                        auto font=item->font();
                        font.setBold(reference);
                        item->setFont(font);
                        item->setBackground(reference?QBrush(QColor("#303030")):QBrush());
                    }
                }
            }
            if(summary)t->resizeColumnsToContents();
            if(summary||t->rowCount())t->resizeRowsToContents();
        }
        if(!keepCards)cards->addStretch();
        if(!sampleWidths && !keepReading){
            QSignalBlocker guard(sampleTable->horizontalHeader());
            int lo[]={46,96,92,120,66,58,122,132,54,66,66,68,66,66,66};
            int hi[]={76,180,190,260,96,82,178,190,72,96,96,92,92,92,92};
            sampleTable->resizeColumnsToContents();
            for(int j=0;j<15;++j)sampleTable->setColumnWidth(j,std::clamp(sampleTable->columnWidth(j)+10,lo[j],hi[j]));
        }
        syncMarkers();
    }
    void editSample(QString op,int row=-1,QString value={},QJsonArray selection={}){
        QJsonObject cmd{{"op",op},{"row",row},{"value",value},{"session_name",session.name->text().trimmed()}};
        if(!selection.isEmpty())cmd["rows"]=selection;
        try{
            displaySamples(text(editor.sample_action(QJsonDocument(cmd).toJson(QJsonDocument::Compact).toStdString())),op);
        }catch(...){displaySamples(text(editor.sample_state()));throw;}
        if(op=="delete")statusBar()->showMessage(selection.size()>1
            ?tr("Tomas de color eliminadas: %1").arg(selection.size())
            :tr("Toma de color eliminada")+QString(": %1").arg(row+1));
        if(op=="clear")statusBar()->showMessage(tr("Tomas de color limpiadas"));
        if(op=="new")statusBar()->showMessage("Conjunto activo: "+activeGroup->currentText());
        if(op=="marker")statusBar()->showMessage("Color de marcador actualizado: "+QString::number(row+1));
    }
    QJsonObject sampleProfiles(){
        QJsonObject result;
        for(auto *box:{gamutA,gamutB}){
            QString k=box==gamutA?"a":"b",v=box->currentData().toString(),caption=box->currentText();
            if(v=="source"){
                auto path=iccFiles->currentData().toString();
                if(existing->isChecked()&&QFileInfo(path).isFile()){
                    v=path;caption=iccFiles->currentText();
                    for(auto entry:profiles){
                        auto spec=entry.toObject();
                        if(spec["source"].toString()=="generated"&&QFileInfo(spec["path"].toString())==QFileInfo(path)){
                            result["generated"]=path;caption="ICC generado";break;
                        }
                    }
                } else if(box==gamutA)caption="ICC imagen";
                else {v="";caption="sin perfil";}
            }else if(v=="monitor"){
                v=text(active_monitor());
                result["monitor"]=v;
                if(v.isEmpty())caption="sin perfil";
            }else if(v=="custom"){
                v=box->property("custom").toString();
                caption=v.isEmpty()?"sin perfil":"ICC "+k.toUpper()+": "+QFileInfo(v).fileName();
            }
            result[k]=v;result["label_"+k]=caption;
        }
        return result;
    }
    void readSamples(bool add,QPointF p={}){
        if(!loaded||editor.decoding()||rendering||sampling){
            if(add)throw std::runtime_error("Espere a que termine el cálculo actual");
            if(loaded)sampleDelay.start();
            return;
        }
        auto rows=sampleModel["data"].toObject()["samples"].toArray();
        if(!add&&rows.isEmpty())return;
        auto screen=viewer->result();
        require(!screen.isNull(),"No hay imagen cargada para muestrear.");
        sampleDelay.stop();
        auto cmd=sampleProfiles();
        cmd["session_name"]=session.name->text().trimmed();
        auto root=sessionRoot.isEmpty()?session.root->text().trimmed():sessionRoot;
        cmd["profile_root"]=QDir::toNativeSeparators(root);
        cmd["op"]=add?"add":"refresh";
        if(add){
            cmd["x"]=p.x();cmd["y"]=p.y();cmd["matrix"]=matrix->currentText();
            rows.append(cmd);
        }
        QJsonArray markers;
        if(add){
            // The new reading must not overwrite previously chosen colours.
            while(markers.size()+1<rows.size())markers.append(QJsonValue::Null);
            rows=QJsonArray{rows.last()};
        }
        for(auto r:rows){
            auto s=r.toObject();
            auto point=samplePixel({s["x"].toDouble(),s["y"].toDouble()},screen.size());
            auto radius=std::clamp(s["matrix"].toString().section('x',0,0).toInt()/2,0,8);
            auto crop=screen.copy(sampleBounds(point,radius,screen.size())).convertToFormat(QImage::Format_RGB888);
            QJsonArray channels;
            for(int c=0;c<3;++c){
                QList<int> pixels;
                for(int y=0;y<crop.height();++y)for(int x=0;x<crop.width();++x)
                    pixels.append(crop.constScanLine(y)[3*x+c]);
                require(!pixels.isEmpty(),"Muestra vacía");
                std::sort(pixels.begin(),pixels.end());
                int n=pixels.size();
                channels.append((pixels[n/2]+pixels[(n-1)/2])/2.);
            }
            markers.append(channels);
        }
        cmd["markers"]=markers;
        auto result=text(editor.sample_action(QJsonDocument(cmd).toJson(QJsonDocument::Compact).toStdString()));
        if(!result.isEmpty()){displaySamples(result);return;}
        addingSample=add;
        if(add)statusBar()->showMessage(tr("Ejecutando:")+QString(" ")+tr("Cuentagotas Lab"));
        sampling=true;sampleLabel->setText("Color Lab: calculando...");timer.start();
    }
    void finishSamples(bool wait){
        if(!sampling)return;
        try{
            auto result=text(editor.take_samples(wait));
            if(result.isEmpty())return;
            sampling=false;
            if(QJsonDocument::fromJson(result.toUtf8()).object()["discarded"].toBool()){
                // A different image, edit or sheet superseded this worker.
                // Display only the current sheet. Never acknowledge a stale add.
                displaySamples(text(editor.sample_state()));
                if(!rendering && pending.isEmpty() && !editor.decoding() &&
                   !editor.is_overview() && pendingReadings(sampleModel))sampleDelay.start();
                return;
            }
            const bool wasPending=pendingReadings(sampleModel);
            displaySamples(result);
            if(wasPending&&!addingSample&&editor.saved_photo())autosave.start();
            if(!addingSample&&sampleTable->rowCount()&&!pendingReadings(sampleModel))
                sampleLabel->setText(tr("Color Lab: %1 muestras actualizadas").arg(sampleTable->rowCount()));
            if(addingSample&&!rendering&&pending.isEmpty()){
                statusBar()->showMessage(tr("Completado:")+QString(" ")+tr("Cuentagotas Lab"));
                progress.finishTask();
                timer.start();
            }
        }catch(...){sampling=false;displaySamples(text(editor.sample_state()));throw;}
    }
    QWidget *buildSamples(){
        auto *page=new QWidget;auto *layout=ui::column(page);
        auto field=[](QString title,QComboBox *box){
            auto *pair=new QWidget;
            auto *line=new QHBoxLayout(pair);
            line->setContentsMargins(0,0,0,0);line->setSpacing(6);
            auto *caption=new QLabel(title);
            caption->setBuddy(box);box->setAccessibleName(title);
            line->addWidget(caption);line->addWidget(box,1);
            return pair;
        };
        picker->setCheckable(true);pickerIcon->setCheckable(true);
        viewer->toolChanged=[this](int id){
            if(!detail.actions.isEmpty())detail.actions[0]->setChecked(id==15);
            colors.sample->setChecked(id==14);
            pickerIcon->setChecked(id==9);
            picker->setChecked(id==9);
            if(cropAction)cropAction->setChecked(id==8);
            if(cropButton)cropButton->setChecked(id==8);
        };
        connect(picker,&QPushButton::clicked,this,[this](bool on){attempt([&]{togglePicker(on);});});
        connect(pickerIcon,&QToolButton::clicked,this,[this](bool on){attempt([&]{togglePicker(on);});});
        for(int r:{0,1,2,4,8})matrix->addItem(QString("%1x%1").arg(2*r+1),r);
        matrix->setCurrentIndex(2);
        connect(matrix,&QComboBox::currentIndexChanged,this,[this]{viewer->radius=matrix->currentData().toInt();viewer->viewport()->update();});
        sampleView->addItems({"Tabla","Fichas"});
        connect(sampleView,&QComboBox::currentIndexChanged,sampleStack,&QStackedWidget::setCurrentIndex);
        layout->addWidget(new ui::ControlRows({picker,field("Matriz",matrix),field("Vista",sampleView)}));
        auto *create=button("Nuevo conjunto",[this]{
            bool ok=false;
            auto name=QInputDialog::getText(this,"Nuevo conjunto","Nombre del conjunto",QLineEdit::Normal,QString("Conjunto %1").arg(activeGroup->count()+1),&ok);
            if(ok)editSample("new",-1,name);
        });
        for(auto *box:{activeGroup,groupRef}){
            // A saved group name must never determine the width of the panel.
            box->setSizeAdjustPolicy(QComboBox::AdjustToMinimumContentsLengthWithIcon);
            box->setMinimumContentsLength(6);
            connect(box,&QComboBox::currentIndexChanged,this,[this,box]{attempt([&]{editSample(box==groupRef?"group_reference":"active_group",-1,box->currentText());});});
        }
        layout->addWidget(new ui::ControlRows({field("Conjunto",activeGroup),create}));
        layout->addWidget(field("Ref conjunto",groupRef));
        layout->addWidget(sampleLabel);
        auto *header=new QHBoxLayout;header->addWidget(new QLabel("Lectura colorimétrica"));header->addStretch();
        precision->setText("i");precision->setFixedSize(22,22);
        precision->setAutoRaise(true);precision->setCursor(Qt::PointingHandCursor);
        precision->setAccessibleName("Precisión colorimétrica");
        connect(precision,&QToolButton::clicked,this,[this]{
            QMessageBox::information(this,tr("Precisión colorimétrica"),
                tr("Aviso de precision: Lab, Delta E y gamut solo son fiables si esta imagen "
                   "usa un ICC generado por ProbRAW; con perfiles genericos son orientativos."));
        });
        header->addWidget(precision);layout->addLayout(header);
        for(auto *t:{sampleTable,groupTable}){
            t->setColumnCount(15);t->setSelectionBehavior(QAbstractItemView::SelectRows);
            t->setAlternatingRowColors(true);t->verticalHeader()->hide();
            t->setEditTriggers(t==sampleTable?QAbstractItemView::AllEditTriggers:QAbstractItemView::NoEditTriggers);
        }
        sampleTable->setHorizontalHeaderLabels({"#","Conjunto","Nombre","Nota","Pos","Matriz","RGB","Lab","C*","A","B","Comun","DE76 ref","DE00 ref","DC* ref"});
        auto *refreshSamples=new QAction(tr("Actualizar diferencias de la tabla"),sampleTable);
        sampleTable->addAction(refreshSamples);
        refreshSamples->setShortcut(QKeySequence::Refresh);
        refreshSamples->setShortcutContext(Qt::WidgetWithChildrenShortcut);
        connect(refreshSamples,&QAction::triggered,this,[this]{
            if(!sampling)displaySamples(text(editor.sample_state()),"refresh");
        });
        connect(sampleTable->horizontalHeader(),&QHeaderView::sectionResized,this,[this]{sampleWidths=true;});
        connect(sampleTable,&QTableWidget::itemSelectionChanged,this,[this]{syncMarkers();});
        connect(sampleTable,&QTableWidget::itemChanged,this,[this](QTableWidgetItem *item){
            if(!item||item->column()<1||item->column()>3)return;
            attempt([&]{editSample(QStringList{"","group","name","note"}.at(item->column()),item->row(),item->text());});
        });
        auto *container=new QWidget;cards=ui::column(container);
        cards->setSizeConstraint(QLayout::SetMinAndMaxSize);
        sampleStack->setMinimumHeight(172);
        // Reveal the focused card inside this viewport before the outer
        // form scrolls to it. Both areas use the same keyboard focus order.
        auto *scroll=ui::formScroll(container);
        scroll->setFrameShape(QFrame::StyledPanel);scroll->setFrameShadow(QFrame::Sunken);
        sampleStack->addWidget(sampleTable);sampleStack->addWidget(scroll);layout->addWidget(sampleStack,1);
        auto *row=new QHBoxLayout;row->addWidget(samplePlot,1);
        samplePlot->setAccessibleName("Gama visual de los conjuntos de muestras en Lab a*b*");
        auto *expand=new QToolButton;expand->setText(QStringLiteral("↗"));
        expand->setAccessibleName("Ampliar grafico de muestras Lab a*b*");
        expand->setToolTip("Ampliar grafico de muestras Lab a*b*");
        connect(expand,&QToolButton::clicked,this,[this]{
            QDialog d(this);d.setWindowTitle(tr("Grafico de muestras Lab a*b*"));
            auto *l=new QVBoxLayout(&d);auto *plot=new SamplePlot;plot->setData(sampleModel["data"].toObject());
            plot->setMinimumSize(720,520);plot->setMaximumHeight(QWIDGETSIZE_MAX);l->addWidget(plot,1);
            auto *close=new QDialogButtonBox(QDialogButtonBox::Close);connect(close,&QDialogButtonBox::rejected,&d,&QDialog::reject);
            l->addWidget(close);d.resize(820,620);d.exec();
        });
        row->addWidget(expand,0,Qt::AlignTop);layout->addLayout(row);
        groupTable->setHorizontalHeaderLabels({"Conjunto","n","RGB medio","Lab medio","C*","Disp DE00","Max DE00","Ref","Sim %","DE76 c","DE00 c","DE00 min","DE00 med","DE00 max","DC*"});
        groupTable->setMaximumHeight(132);groupTable->horizontalHeader()->setSectionResizeMode(QHeaderView::ResizeToContents);
        groupTable->setToolTip("Sim %: porcentaje bidireccional de puntos cuyo vecino mas cercano en el otro conjunto esta a DE00 <= 3.");
        layout->addWidget(groupTable);
        auto *marker=button("Color marcador",[this]{sampleMarker(selectedSample());});
        auto *remove=button("Eliminar seleccion",[this]{
            QJsonArray indices;
            for(const auto &index:sampleTable->selectionModel()->selectedRows())indices.append(index.row());
            if(indices.isEmpty())statusBar()->showMessage(tr("Selecciona una toma de color para eliminarla"));
            else editSample("delete",indices.first().toInt(),{},indices);
        });
        auto *clear=button("Limpiar tomas",[this]{
            if(sampleTable->rowCount())editSample("clear");
            else statusBar()->showMessage("No hay tomas de color que limpiar");
        });
        layout->addWidget(new ui::ControlRows({marker,remove,clear}));
        sampleDelay.setInterval(250);sampleDelay.setSingleShot(true);
        connect(&sampleDelay,&QTimer::timeout,this,[this]{attempt([this]{readSamples(false);});});
        displaySamples(text(editor.sample_state()));
        return page;
    }
    QWidget *buildGamut(){
        auto *page=new QWidget;auto *layout=ui::column(page);
        auto *grid=new QGridLayout;grid->setHorizontalSpacing(6);grid->setVerticalSpacing(4);
        for(auto *box:{gamutA,gamutB}){
            int i=box==gamutA?0:1;QString tag=i?"B":"A";
            grid->addWidget(new QLabel("Perfil "+tag),0,2*i);grid->addWidget(box,0,2*i+1);grid->setColumnStretch(2*i+1,1);
            box->addItem("ICC elegido / salida actual","source");box->addItem("Monitor","monitor");
            box->addItem("sRGB","sRGB");box->addItem("Adobe RGB (1998)","Adobe RGB");
            box->addItem("ProPhoto RGB","ProPhoto RGB");box->addItem("ICC personalizado","custom");
            box->setCurrentIndex(i?2:0);
            auto *path=new QLineEdit;auto *label=new QLabel("ICC "+tag);
            auto *pick=button("...",[this,path]{
                auto p=QFileDialog::getOpenFileName(this,"Perfil personalizado",{},"ICC (*.icc *.icm)");
                if(!p.isEmpty())path->setText(p);
            });
            pick->setMaximumWidth(36);grid->addWidget(label,i+1,0);grid->addWidget(path,i+1,1);grid->addWidget(pick,i+1,2);
            connect(path,&QLineEdit::textChanged,this,[this,box](QString v){box->setProperty("custom",v);sampleDelay.start();});
            auto showCustom=[=,this]{
                bool on=box->currentData()=="custom";path->setVisible(on);label->setVisible(on);pick->setVisible(on);
                if(loaded)sampleDelay.start();
            };
            connect(box,&QComboBox::currentIndexChanged,this,showCustom);showCustom();
        }
        layout->addLayout(grid);
        auto *row=new QHBoxLayout;row->addWidget(gamutStatus,1);
        auto *mode=new QComboBox;mode->addItems({"Lab 3D","Lab 2D"});row->addWidget(mode);
        row->addWidget(button("Actualizar",[this]{
            auto spec=sampleProfiles();
            auto key=[&](QString k){auto v=spec[k].toString();return v=="source"?space->currentText():v;};
            auto result=QJsonDocument::fromJson(text(gamut_pair(bytes(key("a")),bytes(key("b")))).toUtf8()).object();
            gamutPreview->load(result);gamutStatus->setText(QString("%1 puntos por perfil").arg(result["wire"].toArray().size()));
            if(sampleTable->rowCount())readSamples(false);
        }));
        layout->addLayout(row);
        auto *area=new QHBoxLayout;gamutPreview->setMinimumSize(90,160);area->addWidget(gamutPreview,1);
        auto *holder=new QWidget;auto *slice=ui::column(holder);auto *value=new QLabel("L* 50");value->setAlignment(Qt::AlignCenter);
        auto *slider=new QSlider(Qt::Vertical);slider->setRange(0,100);slider->setValue(50);slider->setToolTip("Corte de luminosidad L* para Lab 2D");
        slice->addWidget(value);slice->addWidget(slider,1);area->addWidget(holder);holder->hide();
        connect(slider,&QSlider::valueChanged,this,[this,value](int v){value->setText(QString("L* %1").arg(v));gamutPreview->lightness=v;gamutPreview->update();});
        connect(mode,&QComboBox::currentIndexChanged,this,[this,holder](int v){holder->setVisible(v);gamutPreview->slice=v;gamutPreview->update();});
        layout->addLayout(area,1);
        return page;
    }
    QLabel *chartStats=ui::note("Sin datos de carta");
    QTableWidget *patchErrors=new QTableWidget(0,9);
    void showChartReport(const QString &path){
        QFile f(path);
        require(f.open(QIODevice::ReadOnly),"No se pudo abrir el informe de carta");
        auto data=QJsonDocument::fromJson(f.readAll()).object();
        if(data.contains("profile"))data=data["profile"].toObject();
        auto meta=data["metadata"].toObject();
        auto rows=data["patch_errors"].toArray(),fallback=meta["diagnostic_matrix_patch_errors"].toArray();
        auto stats=data["error_summary"].toObject();
        if(rows.isEmpty())rows=fallback;
        if(stats.isEmpty())stats=meta["diagnostic_matrix_error_summary"].toObject();
        require(!rows.isEmpty()||!stats.isEmpty(),"Sin datos de carta");
        patchErrors->setSortingEnabled(false);patchErrors->setRowCount(0);
        QList<QPair<double,QString>> worst;
        for(auto item:rows){
            if(!item.isObject())continue;
            auto patch=item.toObject();int r=patchErrors->rowCount();patchErrors->insertRow(r);
            auto id=patch["patch_id"].toVariant().toString();
            patchErrors->setItem(r,0,new QTableWidgetItem(id));
            worst.append({patch["delta_e2000"].toDouble(),id});
            for(int col=1;col<9;++col){
                auto *cell=new QTableWidgetItem;
                auto values=patch[col<=3?"reference_lab":"profile_lab"].toArray();
                double v=col>=7?patch[col==7?"delta_e76":"delta_e2000"].toDouble():values.at((col-1)%3).toDouble();
                cell->setData(Qt::DisplayRole,std::nearbyint(v*1000.)/1000.);
                if(col==8&&v>=5.){cell->setBackground(QColor(v>=10?"#7f1d1d":"#78350f"));cell->setForeground(QColor(v>=10?"#fee2e2":"#fef3c7"));}
                patchErrors->setItem(r,col,cell);
            }
        }
        patchErrors->setSortingEnabled(true);
        std::stable_sort(worst.begin(),worst.end(),[](auto a,auto b){return a.first>b.first;});
        QStringList top;
        for(const auto &pair:worst.mid(0,3))top<<pair.second+"="+QString::number(pair.first,'f',2);
        auto summary=QString("Parches: %1 | DeltaE2000 media %2 | mediana %3 | p95 %4 | max %5").arg(rows.size());
        for(auto key:{"mean","median","p95","max"})summary=summary.arg(stats[QString(key)+"_delta_e2000"].toDouble(),0,'f',2);
        chartStats->setText(summary+(top.isEmpty()?QString():" | peores: "+top.join(", ")));
        chartStats->setToolTip(path);
    }
    QWidget *buildChartDiagnostics(){
        auto *page=new QWidget;auto *layout=ui::column(page);
        auto *row=new QHBoxLayout;row->addWidget(chartStats,1);
        auto *reload=new QToolButton;reload->setAutoRaise(true);reload->setIcon(style()->standardIcon(QStyle::SP_BrowserReload));
        reload->setToolTip("Actualizar datos de carta desde el informe de perfil");
        connect(reload,&QToolButton::clicked,this,[this]{attempt([this]{
            auto path=chartStats->toolTip();
            if(path.isEmpty())path=QFileDialog::getOpenFileName(this,"Informe de perfil",sessionRoot,"JSON (*.json)");
            if(!path.isEmpty())showChartReport(path);
        });});
        row->addWidget(reload);layout->addLayout(row);
        patchErrors->setHorizontalHeaderLabels({"Parche","L* ref","a* ref","b* ref","L* ICC","a* ICC","b* ICC","DeltaE76","DeltaE2000"});
        patchErrors->setEditTriggers(QAbstractItemView::NoEditTriggers);
        patchErrors->setSelectionBehavior(QAbstractItemView::SelectRows);patchErrors->setAlternatingRowColors(true);
        patchErrors->setSortingEnabled(true);
        int widths[]={58,70,70,70,70,70,70,74,88};
        for(int i=0;i<9;++i)patchErrors->setColumnWidth(i,widths[i]);
        layout->addWidget(patchErrors,1);
        return page;
    }
