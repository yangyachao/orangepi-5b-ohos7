#!/system/bin/sh
# The OH7 SCB binary looks up startupguide, while the shipped app uses startup_guide.
# Never set consent flags or start on an unreadable/ambiguous database.
db=/data/app/el1/0/database/com.ohos.settingsdata/entry/rdb/settingsdata.db
query="SELECT CASE WHEN EXISTS(SELECT 1 FROM SETTINGSDATA
       WHERE KEYWORD='device_provisioned' AND VALUE='1')
       OR EXISTS(SELECT 1 FROM USER_SETTINGSDATA_SECURE_100
       WHERE KEYWORD='user_setup_complete' AND VALUE='1')
       THEN 'done' ELSE 'pending' END;"
attempt=0
while [ "$attempt" -lt 15 ]; do
    if [ -s "$db" ] && status=$(/system/bin/sqlite3 -readonly "$db" "$query"); then
        case "$status" in
            done) exit 0 ;;
            pending)
                # OH7 aa can return 0 even when AMS rejects the caller.
                result=$(/system/bin/aa start -b com.ohos.startup_guide \
                    -a com.ohos.startupguide.MainAbility 2>&1) || exit 2
                case "$result" in
                    *"start ability successfully."*) exit 0 ;;
                    *) exit 2 ;;
                esac
                ;;
            *) exit 1 ;;
        esac
    fi
    attempt=$((attempt + 1))
    /system/bin/sleep 2
done
exit 1
