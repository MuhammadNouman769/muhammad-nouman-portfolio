from datetime import timezone as dt_tz


def _fmt(dt):
    return dt.astimezone(dt_tz.utc).strftime('%Y%m%dT%H%M%SZ')


def _esc(text):
    return (text or '').replace('\\', '\\\\').replace(';', '\\;').replace(',', '\\,').replace('\n', '\\n')


def make_ics(booking, owner_name):
    lines = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//Portfolio//Booking//EN', 'METHOD:PUBLISH', 'BEGIN:VEVENT',
             f'UID:{booking.token}@portfolio', f'DTSTAMP:{_fmt(booking.created_at)}',
             f'DTSTART:{_fmt(booking.start)}', f'DTEND:{_fmt(booking.end)}',
             f'SUMMARY:{_esc("Call with " + owner_name)}',
             f'DESCRIPTION:{_esc((booking.topic or "Intro call") + (chr(10) + booking.meeting_link if booking.meeting_link else ""))}']
    if booking.meeting_link:
        lines.append(f'LOCATION:{_esc(booking.meeting_link)}')
    lines += [f'STATUS:{"CONFIRMED" if booking.status in ("confirmed", "done") else "TENTATIVE"}', 'END:VEVENT', 'END:VCALENDAR']
    return '\r\n'.join(lines) + '\r\n'
