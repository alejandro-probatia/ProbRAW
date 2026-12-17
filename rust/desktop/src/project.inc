// Session controls shared with the Python desktop. Capture a delta so a
// save does not replace unedited or unknown fields in older session files.
    QJsonObject savedProject;
    QString activeFile;

    QJsonObject projectFields() const {
        auto path=[](QLineEdit *field){return QDir::toNativeSeparators(field->text().trimmed());};
        QJsonArray charts;
        for(const auto &file:selectedCharts)charts.append(QDir::toNativeSeparators(file));
        return {{"batch_input_dir",path(batchInput)},{"batch_output_dir",path(batchOutput)},
                {"profile_charts_dir",path(references)},{"profile_chart_files",charts},
                {"profile_output_path",path(findChild<QLineEdit*>("profileOutput"))},
                {"recipe_path",path(recipePath)},{"batch_apply_adjustments",batchAdjust->isChecked()},
                {"tiff_compression",decode.compression->currentData().toString()},
                {"tiff_maxworkers",decode.workers->value()}};
    }
    std::string projectChanges() const {
        auto changes=projectFields();
        for(auto it=savedProject.begin();it!=savedProject.end();++it)
            if(changes.value(it.key())==it.value())changes.remove(it.key());
        return QJsonDocument(changes).toJson(QJsonDocument::Compact).toStdString();
    }
    void restoreProject(const QJsonObject &state) {
        QScopedValueRollback<bool> guard(updating,true);
        auto path=[&](QString key){return QDir::toNativeSeparators(state[key].toString());};
        batchInput->setText(path("batch_input_dir"));
        batchOutput->setText(path("batch_output_dir"));
        batchAdjust->setChecked(state["batch_apply_adjustments"].toBool(true));
        recipePath->setText(path("recipe_path"));
        QStringList selected;
        for(const auto &v:state["profile_chart_files"].toArray())
            selected.append(QDir::fromNativeSeparators(v.toString()));
        setChartSelection(selected);
        references->setText(path("profile_charts_dir"));
        auto *output=findChild<QLineEdit*>("profileOutput");
        const auto dest=path("profile_output_path");
        profileFormat->setCurrentIndex(dest.endsWith(".icm",Qt::CaseInsensitive)?1:0);
        output->setText(dest);
        output->setModified(true);
        setDirectory(state["start"].toString(),true);
        savedProject=projectFields();
    }

    void refreshRecent(bool remember=false) {
        QSignalBlocker guard(session.recent);
        const auto old=session.recent->currentData().toString();
        session.recent->clear();
        if(!testing || !preferencesPath().isEmpty()) {
            auto &ini=windowSettings;
            const auto key=QStringLiteral("session/recent_roots");
            QVariant raw=ini.value(key);
            if(!raw.isValid()){
                QSettings legacy(QSettings::IniFormat,QSettings::UserScope,"ProbRAW","Desktop");
                raw=legacy.value(key);
            }
            QStringList candidates;
            if(remember)candidates<<sessionRoot;
            const auto list=QJsonDocument::fromJson(raw.toString().toUtf8());
            if(list.isArray()){
                for(auto item:list.array())candidates<<item.toString();
            }else if(raw.canConvert<QStringList>())candidates<<raw.toStringList();
            else candidates<<raw.toString();
            QStringList seen;
            rust::Vec<rust::String> recent;
            for(auto candidate:candidates){
                candidate=QDir::fromNativeSeparators(candidate.trimmed());
                if(candidate.isEmpty())continue;
                if(candidate=="~"||candidate.startsWith("~/"))candidate.replace(0,1,QDir::homePath());
                auto path=QDir(candidate).canonicalPath();
                if(path.isEmpty()||seen.contains(path))continue;
                QDir dir(path);
                QFile file(dir.filePath("00_configuraciones/session.json"));
                if(!file.exists())file.setFileName(dir.filePath("config/session.json"));
                if(!file.open(QIODevice::ReadOnly))continue;
                auto name=QJsonDocument::fromJson(file.read(4194304)).object()["metadata"].toObject()["name"].toString();
                if(name.isEmpty())name=dir.dirName();
                const auto display=QDir::toNativeSeparators(path);
                seen<<path;
                recent.push_back(bytes(display));
                session.recent->addItem(name+" - "+display,display);
                if(remember&&seen.size()==10)break;
            }
            if(remember){
                ini.setValue("session/last_root",QDir::toNativeSeparators(sessionRoot));
                ini.setValue(key,text(recent_roots(std::move(recent))));
                syncSettings(ini);
            }
        }
        if(!session.recent->count())session.recent->addItem("No hay sesiones recientes","");
        else if(!old.isEmpty()&&session.recent->findData(old)>=0)session.recent->setCurrentIndex(session.recent->findData(old));
    }
