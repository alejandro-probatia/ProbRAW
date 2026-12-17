// Read the same settings as make_app_settings(). Old native builds stored
// a single JSON object in Desktop.ini. Use it only for keys not yet migrated.
static QString preferencesPath(){
    auto path=qEnvironmentVariable("PROBRAW_SETTINGS_DIR").trimmed();
    if(path.isEmpty())path=qEnvironmentVariable("NEXORAW_SETTINGS_DIR").trimmed();
    path=QDir::fromNativeSeparators(path);
    if(path=="~"||path.startsWith("~/"))path.replace(0,1,QDir::homePath());
    return path;
}
static QSettings appSettings(){
    if(!preferencesPath().isEmpty())
        return QSettings(QSettings::IniFormat,QSettings::UserScope,"ProbRAW","ProbRAW");
    return QSettings("ProbRAW","ProbRAW");
}
static bool enabledPreference(const QVariant &value){
    return QStringList{"1","true","yes","on"}.contains(value.toString().trimmed().toLower());
}
static void migrateDisplayDefaults(QSettings &ini){
    if(enabledPreference(ini.value("display/system_profile_default_v1")))return;
    ini.setValue("display/color_management_enabled",true);
    if(ini.value("display/monitor_profile").toString().trimmed().isEmpty()){
        const auto detected=text(detected_monitor());
        if(!detected.isEmpty())ini.setValue("display/monitor_profile",detected);
    }
    ini.setValue("display/system_profile_default_v1",true);
    ini.sync();
}
static constexpr struct {
    const char *field;
    const char *key;
} signatureSettings[]={
    {"PROOF_KEY","proof/key_path"},
    {"PROOF_PUBLIC_KEY","proof/public_key_path"},
    {"PROOF_SIGNER_NAME","proof/signer_name"},
    {"C2PA_CERT","c2pa/cert_path"},
    {"C2PA_KEY","c2pa/key_path"},
    {"C2PA_ALG","c2pa/alg"},
    {"C2PA_TIMESTAMP_URL","c2pa/timestamp_url"},
    {"C2PA_SIGNER_NAME","c2pa/signer_name"}
};
static QJsonObject desktopPreferences(){
    auto ini=appSettings();
    QSettings old(QSettings::IniFormat,QSettings::UserScope,"ProbRAW","Desktop");
    const auto legacy=QJsonDocument::fromJson(old.value("app/preferences").toByteArray()).object();
    QJsonObject data;
    for(const auto &[field,key]:signatureSettings){
        if(ini.contains(key))data[field]=ini.value(key).toString();
        else if(legacy.contains(field))data[field]=legacy[field].toString();
    }
    data["auto"]=ini.contains("display/manual_override_enabled")
        ? !enabledPreference(ini.value("display/manual_override_enabled"))
        : legacy["auto"].toBool(true);
    data["monitor"]=ini.value("display/monitor_profile",legacy["monitor"].toString()).toString();
    return data;
}

static void syncSettings(QSettings &ini){
    ini.sync();
    require(ini.status()==QSettings::NoError,"No se pudieron guardar las preferencias");
}
