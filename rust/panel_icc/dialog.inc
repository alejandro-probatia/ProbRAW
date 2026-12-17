{
    require(QDir(sample).exists(".qa-monitor") && QDir(sample).exists(".icc-ui"),"Falta sesión de ensayo");
    require(testAttribute(Qt::WA_DontShowOnScreen) && QApplication::platformName()=="offscreen","Solo fuera de pantalla");
    QApplication::setActiveWindow(this);
    tabs->setCurrentIndex(1);
    right->setCurrentIndex(0);
    auto *area=qobject_cast<QScrollArea*>(right->widget(0));
    require(area,"Panel ICC");
    auto *mode=area->findChild<QRadioButton*>("chartMode");
    auto *path=area->findChild<QLineEdit*>("profileOutput");
    require(area && mode && path,"Controles ICC");
    auto *page=area->widget();
    auto *vp=area->viewport();
    auto *hbar=area->horizontalScrollBar(),*vbar=area->verticalScrollBar();
    auto flush=[](){for(int i=0;i<6;++i)QCoreApplication::processEvents();};
    auto locate=[&](QWidget *control){return QRect(control->mapTo(vp,QPoint()),control->size());};
    auto fits=[&](QWidget *control){return vp->rect().contains(locate(control)) && control->isVisibleTo(vp);};
    auto find=[&](QString name)->QPushButton*{
        for(auto *b:page->findChildren<QPushButton*>())if(b->text()==name)return b;
        throw std::runtime_error(bytes("Falta el botón "+name));
    };
    auto click=[&](QWidget *widget){
        auto center=widget->rect().center();
        if(qobject_cast<QRadioButton*>(widget))
            center.setX(widget->style()->pixelMetric(QStyle::PM_ExclusiveIndicatorWidth,nullptr,widget)/2);
        if(childAt(widget->mapTo(this,center))!=widget)return false;
        for(auto type:{QEvent::MouseButtonPress,QEvent::MouseButtonRelease}){
            QMouseEvent e(type,center,widget->mapToGlobal(center),Qt::LeftButton,
                type==QEvent::MouseButtonPress?Qt::LeftButton:Qt::NoButton,Qt::NoModifier);
            QApplication::sendEvent(widget,&e);
        }
        flush();
        return true;
    };
    auto key=[](QWidget *widget,Qt::Key k){
        for(auto type:{QEvent::KeyPress,QEvent::KeyRelease}){
            QKeyEvent e(type,k,k==Qt::Key_Backtab?Qt::ShiftModifier:Qt::NoModifier);
            QApplication::sendEvent(widget,&e);
        }
    };
    QList<QWidget*> controls{standard,space,existing,iccFiles,mode,references,referenceList,
        find("Importar JSON"),find("Nueva personalizada"),find("Editar tabla"),find("Validar"),
        referencePath,path,profileType,profileConfidence,profileFallback,profileFormat,
        profileModel,profileQuality,profileExtra,find("Recomendado"),find("Marcar en visor"),
        find("Limpiar puntos"),find("Guardar detección"),find("Generar ICC con carta"),profileOutput};
    for(auto *b:page->findChildren<QPushButton*>())if(!controls.contains(b))controls.append(b);
    QList<QWidget*> content=controls;
    for(auto *label:page->findChildren<QLabel*>())content.append(label);
    for(auto *tool:page->findChildren<QToolButton*>())
        if(!qobject_cast<QLineEdit*>(tool->parentWidget()) && !tool->text().isEmpty())content.append(tool);
    QJsonObject states;
    settle();
    auto view=[&](const QSize &dims,int requested){
        resize(dims);
        resetLayout();
        if(requested)split->setSizes({260,split->width()-260-requested-2*split->handleWidth(),requested});
        settle();
        const auto name=QString("%1-%2").arg(dims.width()).arg(requested);
        QJsonObject info;
        auto capture=[&](QString tag){
            flush();
            require(area->grab().save(dir.filePath("rust-"+name+"-"+tag+".png")),"Captura");
        };
        auto dimensions=[&]{
            return QJsonArray{width(),height(),right->width(),vp->width(),page->width(),page->height(),hbar->maximum(),vbar->maximum()};
        };
        auto reveal=[&](QWidget *widget){
            area->ensureWidgetVisible(widget,2,6);
            flush();
        };
        standard->click();
        hbar->setValue(0);vbar->setValue(0);settle();
        info["generic"]=dimensions();
        capture("choice");
        reveal(mode);
        // The previous grid is wider than the viewport. Scroll the
        // start of the radio button (its indicator) into view as well.
        hbar->setValue(0);flush();
        bool hit=click(mode);
        require(hit && mode->isChecked(),QString("Selector ICC %1 hit=%2 x=%3 y=%4").arg(name).arg(hit).arg(locate(mode).x()).arg(locate(mode).y()).toUtf8().constData());
        require(mode->isChecked() && referenceList->isEnabled(),"Activación del perfilado");
        settle();
        info["clickMode"]=hit && mode->isChecked();
        hbar->setValue(0);vbar->setValue(0);
        flush();
        info["profile"]=dimensions();
        QJsonArray boxes;
        for(auto *widget:content){
            const auto pos=locate(widget);
            const auto *action=qobject_cast<QAbstractButton*>(widget);
            const auto *label=qobject_cast<QLabel*>(widget);
            auto title=action?action->text():widget->objectName();
            if(label && !label->wordWrap())title=label->text();
            boxes.append(QJsonArray{widget->metaObject()->className(),title,pos.x(),pos.y(),pos.width(),pos.height(),
                widget->sizeHint().width(),widget->heightForWidth(pos.width()),widget->isVisibleTo(vp),widget->isEnabled()});
        }
        info["items"]=boxes;
        auto top=[&](QWidget *widget){
            vbar->setValue(widget->mapTo(page,QPoint()).y()-36);
            hbar->setValue(0);
            flush();
        };
        top(references); capture("reference");
        top(profileFormat); capture("options");
        vbar->setValue(vbar->maximum());capture("manual");
        QJsonArray focus;
        for(int index=0;index<controls.size();++index){
            auto *widget=controls[index];
            if(!widget->isEnabled()||!(widget->focusPolicy()&Qt::TabFocus))continue;
            widget->setFocus(Qt::TabFocusReason);
            flush();
            focus.append(QJsonArray{index,widget->hasFocus(),fits(widget),hbar->value()});
        }
        info["focus"]=focus;
        QJsonArray order;
        references->setFocus(Qt::TabFocusReason);
        flush();
        for(int step=0;step<60;++step){
            auto *field=QApplication::focusWidget();
            if(!field||!page->isAncestorOf(field))break;
            order.append(QJsonArray{controls.indexOf(field),fits(field),hbar->value()});
            if(field==profileOutput)break;
            key(field,Qt::Key_Tab);flush();
        }
        info["tab"]=order;
        QJsonArray reverse;
        for(int step=0;step<60;++step){
            auto *field=QApplication::focusWidget();
            if(!field||!page->isAncestorOf(field))break;
            reverse.append(QJsonArray{controls.indexOf(field),fits(field),hbar->value()});
            if(field==references)break;
            key(field,Qt::Key_Backtab);flush();
        }
        info["reverse"]=reverse;
        profileQuality->setCurrentIndex(3);
        profileModel->setCurrentIndex(3);
        profileExtra->setText("-u -R -v");
        auto *button=find("Recomendado");
        reveal(button);
        bool pressed=click(button);
        info["recommended"]=QJsonArray{pressed,profileModel->currentData().toString(),profileQuality->currentData().toString(),profileExtra->text()};
        auto *reset=find("Limpiar puntos");
        viewer->corners.append(QPointF(7,5));
        updatePoints();
        reveal(reset);
        info["reset"]=click(reset)&&viewer->corners.isEmpty();
        const QString original=iccFile->text();
        const QString oldNote=referenceNote->text();
        const auto savedIndex=referenceList->currentIndex();
        auto longName=QString(128,'W')+"-á.icc";
        iccFile->setText("Imagen seleccionada: "+longName+"\nPerfil de prueba");
        referenceNote->setText("ColorChecker 24 / "+longName);
        referenceList->addItem(longName);
        referenceList->setCurrentIndex(referenceList->count()-1);
        settle();
        info["long"]=dimensions();
        top(iccFile);capture("filename");
        top(referenceNote);capture("description");
        info["names"]=iccFile->text().contains(longName)&&referenceNote->text().endsWith(longName)&&referenceList->currentText()==longName&&referenceList->toolTip().contains(longName);
        info["pathActions"]=QJsonArray{controls[26]->accessibleName(),controls[27]->accessibleName(),controls[28]->accessibleName()};
        info["longLabels"]=QJsonArray{iccFile->height(),iccFile->heightForWidth(iccFile->width()),referenceNote->height(),referenceNote->heightForWidth(referenceNote->width())};
        referenceList->removeItem(referenceList->count()-1);
        referenceList->setCurrentIndex(savedIndex);
        iccFile->setText(original);
        referenceNote->setText(oldNote);
        states[name]=info;
    };
    for(auto size:{QSize(1280,700),QSize(1366,768),QSize(1440,900),QSize(1800,1020)})view(size,0);
    for(int n:{280,320,380,460,600,820,300})view({1800,1020},n);
    QFile file(dir.filePath("rust.json"));
    require(file.open(QIODevice::WriteOnly|QIODevice::NewOnly),"Prueba repetida");
    file.write(QJsonDocument(states).toJson());
    return;
}
