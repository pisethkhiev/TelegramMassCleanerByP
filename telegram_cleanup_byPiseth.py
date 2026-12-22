import asyncio
import os
from datetime import datetime, timezone, timedelta
from telethon import TelegramClient
from telethon.errors import FloodWaitError, MessageDeleteForbiddenError

async def main():
    print("=== Telegram Outgoing Malware Cleanup (IR Tool) ===\n")

    api_id = int(input("Enter API ID (from my.telegram.org): ").strip())
    api_hash = input("Enter API Hash: ").strip()
    hours_back = int(input("Scan how many hours back? (e.g., 48): ").strip() or "48")
    keyword = input("Filter filename keyword (press Enter for ALL .rar files): ").strip().lower()

    #Dry scan for scan only deactivate dry scan do mass deleted of any unwanted file. 
    
    dry_run_input = input("Run in DRY RUN mode first? (Y/n): ").strip().lower()
    dry_run = dry_run_input != "n"

    session_name = "ir_temp_session"
    log_file = f"cleanup_log_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours_back)

    client = TelegramClient(session_name, api_id, api_hash)
    await client.start()

    total_found = 0
    total_deleted = 0

    with open(log_file, "w", encoding="utf-8") as log:
        log.write(f"IR Cleanup Log | DryRun={dry_run} | Cutoff={cutoff.isoformat()} | Keyword={keyword!r}\n")
        log.write("=" * 70 + "\n")

        print(f"\nScanning outgoing .rar files sent after {cutoff.strftime('%Y-%m-%d %H:%M UTC')}...")
        if dry_run:
            print(">>> DRY RUN ACTIVE: Nothing will be deleted. <<<\n")

        async for dialog in client.iter_dialogs():
            to_delete = []

            try:
                async for msg in client.iter_messages(dialog.id, from_user="me"):
                    if msg.date < cutoff:
                        break

                    if msg.file and msg.file.name:
                        fname = msg.file.name.lower()
                        if fname.endswith(".rar") and (keyword == "" or keyword in fname):
                            total_found += 1
                            entry = f"[MATCH] Chat={dialog.name!r} | MsgID={msg.id} | File={msg.file.name} | Date={msg.date.isoformat()}"
                            print(entry)
                            log.write(entry + "\n")
                            to_delete.append(msg.id)
            except FloodWaitError as e:
                print(f"[FLOOD WAIT] Sleeping {e.seconds}s while scanning {dialog.name!r}...")
                await asyncio.sleep(e.seconds + 1)

            if to_delete and not dry_run:
                while True:
                    try:
                        await client.delete_messages(dialog.id, to_delete, revoke=True)
                        total_deleted += len(to_delete)
                        msg_ok = f"  -> DELETED {len(to_delete)} msg(s) for everyone in {dialog.name!r}"
                        print(msg_ok)
                        log.write(msg_ok + "\n")
                        await asyncio.sleep(1.5)
                        break
                    except FloodWaitError as e:
                        print(f"  -> [FLOOD WAIT] Sleeping {e.seconds}s before retrying {dialog.name!r}...")
                        await asyncio.sleep(e.seconds + 1)
                    except MessageDeleteForbiddenError:
                        err = f"  -> FORBIDDEN (cannot delete for everyone) in {dialog.name!r}"
                        print(err)
                        log.write(err + "\n")
                        break
                    except Exception as e:
                        err = f"  -> ERROR in {dialog.name!r}: {e}"
                        print(err)
                        log.write(err + "\n")
                        break

        summary = f"\n--- SUMMARY ---\nTotal matched: {total_found}\nTotal deleted: {total_deleted}\nLog saved to: {log_file}\n"
        print(summary)
        log.write(summary)

    # Terminate this temporary IR session from Telegram's servers immediately
    cleanup_choice = input("Log out and remove this temporary IR session now? (Y/n): ").strip().lower()
    if cleanup_choice != "n":
        await client.log_out()
        print("Temporary session logged out and removed.")
    else:
        await client.disconnect()

    # Double-check local session file removal
    session_file = f"{session_name}.session"
    if os.path.exists(session_file) and cleanup_choice != "n":
        os.remove(session_file)

if __name__ == "__main__":
    asyncio.run(main())
