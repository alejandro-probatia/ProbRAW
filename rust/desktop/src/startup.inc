    // The Python desktop and the current desktop share the ProbRAW settings.
    // Read Desktop.ini only for preferences saved by earlier native builds.
    static constexpr int layoutVersion=5;

    QString savedFolder(const QString &key,const QString &home,bool project) {
        auto &ini=windowSettings;
        QSettings old(QSettings::IniFormat,QSettings::UserScope,"ProbRAW","Desktop");
        auto &source=ini.contains(key)?ini:old;
        const auto value=source.value(key).toString().trimmed();
        if(value.isEmpty())return {};
        const auto path=text(startup_folder(bytes(value),bytes(home),bytes(QDir::tempPath()),project));
        if(path.isEmpty()){
            // Commit the removal before setDirectory writes the fallback.
            // Otherwise Qt on Windows reuses the old INI key's position.
            source.remove(key);
            source.sync();
        }
        return QDir::fromNativeSeparators(path);
    }

    void restoreWindowPreferences() {
        auto &ini=windowSettings;
        QSettings old(QSettings::IniFormat,QSettings::UserScope,"ProbRAW","Desktop");
        auto read=[&](const QString &key,const QVariant &fallback,const QString &oldKey=QString()){
            return ini.value(key,old.value(oldKey.isEmpty()?key:oldKey,fallback));
        };
        const auto geometry=read("window/geometry",{}).toByteArray();
        const bool restored=!geometry.isEmpty() && restoreGeometry(geometry);
        if(!restored && screen()){
            const auto available=screen()->availableGeometry().size();
            if(available.isValid() && (available.width()<width() || available.height()<height()))
                setWindowState(windowState() | Qt::WindowMaximized);
        }
        const auto state=read("window/state",{}).toByteArray();
        if(!state.isEmpty())restoreState(state);
        resetLayout();
        const bool current=ini.value("layout/version").toInt()==layoutVersion;
        const bool legacy=!ini.contains("layout/version");
        for(const auto &[widget,name]:std::array<std::pair<QSplitter*,const char*>,3>{{
            {split,"layout/raw_splitter"},{vertical,"layout/viewer_splitter"},{pair,"layout/compare_splitter"}
        }}){
            auto data=current?ini.value(name):legacy?old.value(name):QVariant();
            if(data.userType()==QMetaType::QByteArray)widget->restoreState(data.toByteArray());
        }
        bool ok=false;
        int size=read("view/thumbnail_size",132,"browser/thumbnail_size").toInt(&ok);
        thumbSize->setValue(ok?std::clamp(size,72,220):132);
        witness->setChecked(enabledPreference(read("view/histogram_clip_witness",true)));
        overlay->setChecked(enabledPreference(read("view/image_clip_overlay",true)));

        connect(thumbSize,&QSlider::valueChanged,this,[this](int size){
            windowSettings.setValue("view/thumbnail_size",size);
        });
        connect(witness,&QCheckBox::toggled,this,[this](bool checked){
            windowSettings.setValue("view/histogram_clip_witness",checked);
        });
        connect(overlay,&QCheckBox::toggled,this,[this](bool checked){
            windowSettings.setValue("view/image_clip_overlay",checked);
        });
        // Carry over a native-only preference even if its value never changes.
        for(auto key:{"view/histogram_clip_witness","view/image_clip_overlay"})
            if(!ini.contains(key)&&old.contains(key))ini.setValue(key,enabledPreference(old.value(key)));
        if(!ini.contains("view/thumbnail_size")&&old.contains("browser/thumbnail_size"))
            ini.setValue("view/thumbnail_size",thumbSize->value());
    }

    void restoreStartup(const QString &home,bool allowSession) {
        auto directory=savedFolder("browser/last_dir",home,false);
        if(directory.isEmpty())directory=home;
        prepareSession(directory);
        const auto last=allowSession?savedFolder("session/last_root",home,true):QString();
        if(!last.isEmpty()){
            try {
                activate(last,false);
                return;
            } catch(const std::exception &error){
                auto &ini=windowSettings;
                const auto key=QStringLiteral("session/last_root");
                if(ini.contains(key))ini.remove(key);
                else QSettings(QSettings::IniFormat,QSettings::UserScope,"ProbRAW","Desktop").remove(key);
                auto message=QString::fromUtf8(error.what());
                const auto prefix=QStringLiteral("json.decoder.JSONDecodeError: ");
                if(message.startsWith(prefix))message.remove(0,prefix.size());
                statusBar()->showMessage(tr("No se pudo restaurar la ultima sesion:")+" "+message);
            }
        }
        if(is_project(bytes(directory)))directory=QDir(directory).filePath("01_ORG");
        setDirectory(directory,true);
    }

    void saveWindowPreferences() const {
        auto &ini=windowSettings;
        ini.setValue("window/geometry",saveGeometry());
        ini.setValue("window/state",saveState());
        ini.setValue("layout/version",layoutVersion);
        ini.setValue("layout/raw_splitter",split->saveState());
        ini.setValue("layout/viewer_splitter",vertical->saveState());
        ini.setValue("layout/compare_splitter",pair->saveState());
        ini.sync();
    }
