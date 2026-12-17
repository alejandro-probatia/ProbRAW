{
    require(QDir(sample).exists(".qa-monitor") && QDir(sample).exists(".muestras"),"Prueba aislada");
    require(testAttribute(Qt::WA_DontShowOnScreen) && QApplication::platformName()=="offscreen","Solo fuera de pantalla");
    QApplication::setActiveWindow(this);
    openImage(QDir(sample).absoluteFilePath("01_ORG/Borde.tiff"));
    finishImage(true);
    paintFrame(true);
    sampleList();
    settle();
    auto *panel=qobject_cast<QScrollArea*>(analysisTabs->widget(3));
    auto *sheet=qobject_cast<QScrollArea*>(sampleStack->widget(1));
    auto find=[&](const QString &name) -> QPushButton * {
        for(auto *b:panel->findChildren<QPushButton*>())if(b->text()==name)return b;
        throw std::runtime_error("No se encuentra la acción");
    };
    auto *create=find("Nuevo conjunto");
    auto *marker=find("Color marcador");
    auto *erase=find("Eliminar seleccion");
    auto *clear=find("Limpiar tomas");
    auto click=[&](QWidget *button){
        const auto center=button->rect().center();
        if(childAt(button->mapTo(this,center))!=button)return false;
        for(auto type:{QEvent::MouseButtonPress,QEvent::MouseButtonRelease}){
            QMouseEvent event(type,center,button->mapToGlobal(center),Qt::LeftButton,
                type==QEvent::MouseButtonPress?Qt::LeftButton:Qt::NoButton,Qt::NoModifier);
            QApplication::sendEvent(button,&event);
        }
        return true;
    };
    require(panel && sheet && click(picker) && viewer->tool==9,"Falta el cuentagotas");
    if(!pending.isEmpty())finishImage(true);
    while(rendering)paintFrame(true);
    settle();
    for(int i=0;i<5;++i){
        if(i==2)editSample("new",-1,"Grises y color");
        matrix->setCurrentIndex(i);
        const QPointF point(50.+70*i,30.+25*i);
        viewer->selected(9,point,point);
        if(!sampling)throw std::runtime_error(bytes(QString("Sin muestra %1: ").arg(i)+statusBar()->currentMessage()));
        finishSamples(true);
    }
    require(sampleTable->rowCount()==5 && groupTable->rowCount()==2,"Tabla de muestras");
    const auto longName=QString("Estudio del parche ") + QString(70,'X');
    sampleTable->item(0,2)->setText(longName);
    sampleTable->item(0,3)->setText("Nota de control: luz continua y flash. Repetir con luz natural.");
    editSample("new",-1,longName);
    QJsonObject states;
    auto view=[&](QSize dims,int requested){
        resize(dims);
        resetLayout();
        if(requested)split->setSizes({requested,split->width()-requested-370-2*split->handleWidth(),370});
        const auto name=QString("%1-%2").arg(dims.width()).arg(requested);
        auto capture=[&](QString tag){
            require(grab().save(dir.filePath("rust-"+name+"-"+tag+".png")),"Captura");
        };
        sampleTable->selectAll();
        sampleView->setCurrentIndex(1);
        picker->setFocus();
        for(auto *area:{panel,sheet}){
            area->horizontalScrollBar()->setValue(0);
            area->verticalScrollBar()->setValue(0);
        }
        settle();
        QJsonObject info;
        info["width"]=QJsonArray{width(),height(),left->width(),panel->viewport()->width()};
        auto ranges=[](QScrollArea *area){
            return QJsonArray{area->horizontalScrollBar()->maximum(),area->verticalScrollBar()->maximum()};
        };
        info["scroll"]=ranges(panel);
        info["cards"]=ranges(sheet);
        info["data"]=QJsonArray{sampleTable->rowCount(),sampleTable->columnCount(),groupTable->rowCount(),groupTable->columnCount(),
            activeGroup->currentText()==longName,sampleTable->item(0,2)->text()==longName};
        info["graph"]=QJsonArray{samplePlot->width(),samplePlot->height()};
        const QList<QWidget*> targets{picker,matrix,sampleView,activeGroup,create,groupRef,precision,marker,erase,clear};
        QJsonArray initial;
        auto shown=[&](QWidget *target){
            const auto center=target->mapTo(this,target->rect().center());
            auto child=childAt(center);
            return (child==target || target->isAncestorOf(child)) &&
                target->visibleRegion().boundingRect()==target->rect() && target->width()>=target->minimumSizeHint().width();
        };
        for(auto *target:targets)initial.append(shown(target));
        info["atTop"]=initial;
        capture("top");
        int labels=0,bad=0;
        for(auto *label:sheet->widget()->findChildren<QLabel*>()){
            ++labels;
            if(label->height()<label->heightForWidth(label->width()))++bad;
        }
        info["text"]=QJsonArray{labels,bad};
        info["groupHelp"]=activeGroup->toolTip()==longName;
        QTextDocument tooltip;
        tooltip.setHtml(samplePlot->toolTip());
        info["legend"]=tooltip.toPlainText().contains("Grises y color") &&
            tooltip.toPlainText().contains("Conjunto 1");
        info["tooltip"]=tooltip.toPlainText();
        bool last=false;
        if(auto *frame=cards->itemAt(4)->widget()){
            for(auto *b:frame->findChildren<QToolButton*>()){
                if(b->text()!="Ver")continue;
                b->setFocus(Qt::TabFocusReason);
                settle();
                auto visibility=[&]{
                    auto r=b->visibleRegion().boundingRect();
                    return QJsonArray{b->hasFocus(),shown(b),r.width(),r.height(),b->width(),b->height(),
                        b->minimumSizeHint().width(),sheet->verticalScrollBar()->value(),
                        panel->verticalScrollBar()->value(),b->mapTo(this,QPoint()).y()};
                };
                info["fifth"]=visibility();
                last=click(b) && selectedSample()==4 && sampleTable->selectionModel()->selectedRows().size()==1;
                info["selection"]=selectedSample();
            }
        }
        info["lastCard"]=last;
        // Tab through every swatch, view button and colour button.
        precision->setFocus();
        QCoreApplication::processEvents();
        QJsonArray actions;
        int visits=0,visible=0;
        for(int i=0;i<25;++i){
            auto *focus=QApplication::focusWidget();
            if(!focus)break;
            QKeyEvent key(QEvent::KeyPress,Qt::Key_Tab,Qt::NoModifier);
            QApplication::sendEvent(focus,&key);
            QCoreApplication::processEvents();
            auto *next=QApplication::focusWidget();
            if(!next || (!sheet->isAncestorOf(next) && next!=sheet))break;
            if(auto *control=qobject_cast<QToolButton*>(next)){
                ++visits;visible+=shown(next);
                actions.append(QJsonArray{control->text(),shown(next),control->width(),control->minimumSizeHint().width()});
            }
        }
        info["cardTabs"]=QJsonArray{visits,visible};
        info["actions"]=actions;
        // Follow the real focus chain, including both tables.
        sampleView->setCurrentIndex(0);
        for(auto *t:{sampleTable,groupTable})t->setCurrentCell(0,0);
        picker->setFocus();
        settle();
        QJsonArray order;
        int steps=0;
        for(;steps<240;++steps){
            auto *focus=QApplication::focusWidget();
            if(!focus)break;
            const int index=targets.indexOf(focus);
            if(index>=0){
                order.append(QJsonArray{index,shown(focus),focus->width(),focus->minimumSizeHint().width()});
                if(focus==clear)break;
            }
            QKeyEvent press(QEvent::KeyPress,Qt::Key_Tab,Qt::NoModifier);
            QApplication::sendEvent(focus,&press);
            if(auto *next=QApplication::focusWidget()){
                QKeyEvent release(QEvent::KeyRelease,Qt::Key_Tab,Qt::NoModifier);
                QApplication::sendEvent(next,&release);
            }
            QCoreApplication::processEvents();
        }
        info["tab"]=order;
        info["steps"]=steps;
        QJsonArray backward;
        for(auto *t:{sampleTable,groupTable}){
            t->setCurrentCell(0,0);t->setFocus();
            QKeyEvent key(QEvent::KeyPress,Qt::Key_Backtab,Qt::ShiftModifier);
            QApplication::sendEvent(t,&key);
            QKeyEvent release(QEvent::KeyRelease,Qt::Key_Backtab,Qt::NoModifier);
            QApplication::sendEvent(t,&release);
            QCoreApplication::processEvents();
            backward.append(!t->hasFocus() && !t->isAncestorOf(QApplication::focusWidget()));
        }
        info["backward"]=backward;
        QJsonArray access;
        for(auto *target:targets){
            target->setFocus(Qt::TabFocusReason);
            QCoreApplication::processEvents();
            access.append(shown(target) && target->hasFocus());
        }
        info["access"]=access;
        settle();
        capture("end");
        picker->setFocus(Qt::BacktabFocusReason);
        settle();
        info["return"]=shown(picker) && picker->hasFocus();
        states[name]=info;
    };
    for(const auto size:{QSize(1280,700),QSize(1366,768),QSize(1440,900),QSize(1800,1020)})view(size,0);
    for(const int n:{270,390,630,280})view({1800,1020},n);
    clear->setFocus();
    settle();
    require(click(clear) && sampleTable->rowCount()==0,"Limpiar tomas");
    QFile file(dir.filePath("rust.json"));
    require(file.open(QIODevice::WriteOnly|QIODevice::NewOnly),"Prueba repetida");
    file.write(QJsonDocument(states).toJson());
    return;
}
