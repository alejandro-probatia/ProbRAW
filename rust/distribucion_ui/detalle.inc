// Only compiled into a disposable copy. Neither images nor settings from a user session.
{
    require(QApplication::platformName()=="offscreen" && QDir(sample).exists(".prueba"),"Solo pruebas aisladas");
    require(testAttribute(Qt::WA_DontShowOnScreen),"Se requiere una prueba sin ventana");
    QApplication::setActiveWindow(this);
    auto *area=qobject_cast<QScrollArea*>(tabs->widget(0));
    auto *body=area->widget();
    auto captureForm=[&](){
        settle();
        auto *layout=body->layout();
        const int width=area->viewport()->width();
        return QJsonObject{{"available",area->viewport()->height()},
                           {"minimum",layout->minimumHeightForWidth(width)},
                           {"preferred",layout->heightForWidth(width)},
                           {"height",body->height()},
                           {"horizontal",area->horizontalScrollBar()->maximum()},
                           {"vertical",area->verticalScrollBar()->maximum()},
                           {"summary",session.updated->height()},
                           {"required",session.updated->heightForWidth(session.updated->width())},
                           {"active",session.active->height()},
                           {"activeRequired",session.active->heightForWidth(session.active->width())}};
    };
    QJsonObject results;
    results["normal"]=captureForm();
    results["active"]=isActiveWindow();
    resize(1280,700);
    results["small"]=captureForm();
    session.directories[2]->setFocus(Qt::TabFocusReason);
    settle();
    auto *end=session.directories[2];
    const auto rect=QRect(end->mapTo(area->viewport(),QPoint()),end->size());
    results["keyboard"]=end->hasFocus() && area->viewport()->rect().contains(rect);
    resize(w,h);
    results["restored"]=captureForm();
    tabs->setCurrentIndex(1);
    const auto root=QDir(sample).absolutePath();
    QJsonArray states;
    auto *clip=QApplication::clipboard();
    const auto first=QDir(root).filePath(QString::fromUtf8("Árbol ñ"));
    for(auto next:{root,first,QDir(first).filePath("WWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWW0123"),root}){
        setDirectory(next,true);
        for(int size:{235,282,460,282}){
            split->setSizes({size,split->width()-size-370,370});
            settle();
            auto expected=QDir::toNativeSeparators(next);
            QJsonObject state{{"requested",size},{"width",folder->width()},{"height",folder->height()},
                  {"tree",tree->height()},{"tip",folder->toolTip()==next},{"text",folder->text()==expected},
                  {"accessible",folder->accessibleName()==expected}};
            // CANDIDATE
            states.append(state);
        }
    }
    results["states"]=states;
    QFile data(dir.filePath("states.json"));
    require(data.open(QIODevice::WriteOnly|QIODevice::NewOnly),"La salida de prueba ya existe");
    data.write(QJsonDocument(results).toJson());
    return;
}