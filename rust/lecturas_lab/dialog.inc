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
    QJsonObject states;
    auto key=[&](int code,Qt::KeyboardModifiers mods=Qt::NoModifier){
        for(auto type:{QEvent::KeyPress,QEvent::KeyRelease}){
            auto *w=QApplication::focusWidget();
            require(w,"Foco perdido");
            QKeyEvent event(type,code,mods);
            QApplication::sendEvent(w,&event);
        }
        settle();
    };
    auto read=[&](int i){
        matrix->setCurrentIndex(i%5);
        QPointF point(50.+70*i,30.+25*i);
        viewer->selected(9,point,point);
        require(sampling,"Sin lectura");
        finishSamples(true);
        settle();
    };
    auto capture=[&](QString name){
        settle();
        QJsonObject state;
        QJsonArray readings,selected,labels;
        for(int r=0;r<sampleTable->rowCount();++r){
            QJsonArray row;
            for(int j=0;j<15;++j)row.append(sampleTable->item(r,j)->text());
            readings.append(row);
            if(sampleTable->selectionModel()->isRowSelected(r,QModelIndex()))selected.append(r);
            auto *card=cards->itemAt(r)->widget();
            for(auto *l:card->findChildren<QLabel*>())if(l->text().contains("DE76 ref "))labels.append(l->text().section(" | ",0,2));
        }
        state["table"]=readings;
        state["selected"]=selected;
        state["cursor"]=sampleTable->currentRow();
        state["marker"]=viewer->selectedMarker;
        state["overlay"]=viewer->markers.size();
        state["cards"]=labels;
        state["reference"]=groupRef->currentText();
        state["caption"]=sampleLabel->text();
        state["description"]=sampleLabel->toolTip();
        state["header"]=sampleTable->horizontalHeaderItem(12)->toolTip();
        state["focus"]=sampleTable->hasFocus();
        QJsonArray summary;
        for(int i=0;i<groupTable->rowCount();++i){
            QJsonArray cells;
            for(int j=0;j<groupTable->columnCount();++j)cells.append(groupTable->item(i,j)->text());
            summary.append(cells);
        }
        state["summary"]=summary;
        auto rows=sampleModel["data"].toObject()["samples"].toArray();
        QJsonArray labs;
        for(auto v:rows)labs.append(v.toObject()["lab"]);
        state["labs"]=labs;
        states[name]=state;
    };
    for(int i=0;i<5;++i){
        if(i==2)editSample("new",-1,"Grises y color");
        read(i);
    }
    capture("initial");
    groupRef->setFocus();
    key(Qt::Key_Down);
    capture("reference");
    sampleTable->item(4,1)->setText("Conjunto 1");
    capture("regroup");
    editSample("new",-1,"Vacio");
    groupRef->setFocus();
    key(Qt::Key_Down);
    capture("empty");
    key(Qt::Key_Up);
    capture("return");
    sampleTable->setCurrentCell(0,0);
    sampleTable->setFocus();
    key(Qt::Key_Down);
    capture("keyboard");
    read(5);
    capture("append");
    erase->setFocus();
    key(Qt::Key_Space);
    capture("delete");
    key(Qt::Key_Space);
    capture("repeat");
    auto restore=[&](bool redo){
        history(redo);
        if(!pending.isEmpty())finishImage(true);
        while(rendering)paintFrame(true);
        if(sampling)finishSamples(true);
        settle();
    };
    restore(false);
    capture("undo");
    restore(true);
    capture("redo");
    sampleTable->setCurrentCell(0,0);
    sampleTable->setFocus();
    key(Qt::Key_Down,Qt::ShiftModifier);
    capture("range");
    erase->setFocus();
    key(Qt::Key_Space);
    capture("removeRange");
    restore(false);
    capture("restoreRange");
    editor.flush_photo();
    auto switchFile=[&](QString file){
        openImage(QDir(sample).absoluteFilePath("01_ORG/"+file));
        finishImage(true);
        while(rendering)paintFrame(true);
        // Wait for the delayed recalculation, including a slow worker.
        for(int i=0;i<25 && (sampling||sampleDelay.isActive());++i){
            if(sampling)finishSamples(true);
            settle();
        }
        require(!sampling&&!sampleDelay.isActive(),"Lectura pendiente tras abrir");
        settle();
    };
    switchFile("Otra.tiff");
    capture("other");
    switchFile("Borde.tiff");
    capture("reopen");
    clear->setFocus();
    key(Qt::Key_Space);
    capture("clear");
    read(0);
    sampleTable->setFocus();
    key(Qt::Key_Home);
    key(Qt::Key_Space);
    capture("only");
    erase->setFocus();
    key(Qt::Key_Space);
    capture("last");
    // Non-contiguous selection made with a range toggle, then undo once.
    for(int i=0;i<4;++i)read(i);
    sampleTable->setCurrentCell(0,0,QItemSelectionModel::ClearAndSelect|QItemSelectionModel::Rows);
    sampleTable->selectionModel()->select(sampleTable->model()->index(2,0),QItemSelectionModel::Select|QItemSelectionModel::Rows);
    capture("apart");
    erase->setFocus();
    key(Qt::Key_Space);
    capture("removeApart");
    restore(false);
    capture("restoreApart");
    QFile file(dir.filePath("rust.json"));
    require(file.open(QIODevice::WriteOnly|QIODevice::NewOnly),"Prueba repetida");
    file.write(QJsonDocument(states).toJson());
    return;
}
