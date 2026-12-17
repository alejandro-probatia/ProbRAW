auto lines=folder->visibleLines();
            int excess=0;
            for(const auto &str:lines)excess=qMax(excess,folder->fontMetrics().horizontalAdvance(str)-folder->contentsRect().width());
            state["excess"]=excess;
            state["rows"]=lines.size();
            state["ellipsis"]=lines.join("").contains(QChar(0x2026));
            state["full"]=lines.isEmpty()?folder->minimumSizeHint().width()<=folder->width():lines.join("")==expected;
            state["suffix"]=lines.isEmpty() || lines.join("").endsWith(next.right(4));
            state["vertical"]=lines.size()*folder->fontMetrics().lineSpacing()<=folder->contentsRect().height();
            folder->setFocus(Qt::TabFocusReason);
            clip->clear();
            QKeyEvent key(QEvent::KeyPress,Qt::Key_C,Qt::ControlModifier);
            QCoreApplication::sendEvent(folder,&key);
            QKeyEvent release(QEvent::KeyRelease,Qt::Key_C,Qt::ControlModifier);
            QCoreApplication::sendEvent(folder,&release);
            state["focused"]=folder->hasFocus();
            state["shortcut"]=folder->hasFocus() && clip->text()==expected;
            clip->clear();
            require(folder->actions().size()==1,"Falta la acción Copiar ruta");
            folder->actions().first()->trigger();
            state["action"]=clip->text()==expected;
            for(bool select:{false,true}){
                clip->setText("control");
                bool opened=false;
                QTimer timer;
                timer.setSingleShot(true);
                connect(&timer,&QTimer::timeout,this,[&]{
                    auto *menu=qobject_cast<QMenu*>(QApplication::activePopupWidget());
                    if(!menu)return;
                    opened=menu->actions()==folder->actions() && menu->actions().first()->isEnabled();
                    if(select && opened){
                        menu->setActiveAction(menu->actions().first());
                    }
                    QKeyEvent key(QEvent::KeyPress,select?Qt::Key_Return:Qt::Key_Escape,Qt::NoModifier);
                    QCoreApplication::sendEvent(menu,&key);
                    if(menu->isVisible())menu->close();
                });
                timer.start(30);
                auto pos=folder->rect().center();
                QContextMenuEvent popup(QContextMenuEvent::Mouse,pos,folder->mapToGlobal(pos));
                QCoreApplication::sendEvent(folder,&popup);
                state[select?"popup":"cancel"]=opened && clip->text()==(select?expected:QString("control"));
            }
            tree->setFocus(Qt::TabFocusReason);