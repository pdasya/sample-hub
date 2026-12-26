"""What an email says, once for both of its versions: plain text and HTML.

Mail programs ignore most of modern CSS, so the HTML uses tables and styles on each element. It
loads nothing from outside: many programs block that, and it would tell when an email was opened.
Outlook for Windows ignores a maximum width and needs the comments with `mso`.
"""

from dataclasses import dataclass
from html import escape

# The picture is a part of the email, see `Mailer`.
LOGO_ID = "logo@sample-hub"

# The colours of the web app.
_TEXT = "#18181b"
_QUIET_TEXT = "#52525b"
_BORDER = "#e4e4e7"
_BACKGROUND = "#fafafa"
_FONT = "font-family:-apple-system,'Segoe UI',Roboto,Helvetica,Arial,sans-serif"


@dataclass(frozen=True, slots=True)
class Code:
    """A code to type in, large."""

    label: str
    value: str

    def as_text(self) -> str:
        return f"{self.label}: {self.value}"

    def as_html(self) -> str:
        return (
            f'<p style="margin:0 0 8px">{escape(self.label)}:</p>'
            '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" '
            f'style="margin:0 0 16px"><tr><td align="center" bgcolor="{_BACKGROUND}" '
            f'style="padding:14px 0 14px 8px;border:1px solid {_BORDER};border-radius:8px;{_FONT};'
            "font-size:30px;line-height:36px;font-weight:600;font-variant-numeric:tabular-nums;"
            f'letter-spacing:8px;color:{_TEXT}">{escape(self.value)}</td></tr></table>'
        )


@dataclass(frozen=True, slots=True)
class Button:
    """A link. The HTML shows its address too, for a program that shows no buttons."""

    label: str
    url: str

    def as_text(self) -> str:
        return f"{self.label}:\n{self.url}"

    def as_html(self) -> str:
        url = escape(self.url)
        return (
            '<table role="presentation" cellpadding="0" cellspacing="0" style="margin:0 0 12px">'
            f'<tr><td bgcolor="{_TEXT}" '
            f'style="border-radius:8px;{_FONT};mso-padding-alt:11px 20px">'
            f'<a href="{url}" style="display:inline-block;padding:11px 20px;color:#ffffff;'
            f'font-weight:600;text-decoration:none">{escape(self.label)}</a></td></tr></table>'
            f'<p style="margin:0 0 16px;color:{_QUIET_TEXT}">Or open this address: '
            f'<a href="{url}" style="color:{_QUIET_TEXT};word-break:break-all">{url}</a></p>'
        )


@dataclass(frozen=True, slots=True)
class Email:
    """A string in `body` is one paragraph."""

    to: str
    subject: str
    heading: str
    body: tuple[str | Code | Button, ...]

    def as_text(self) -> str:
        """Without the heading, which only repeats the subject."""
        parts = (part if isinstance(part, str) else part.as_text() for part in self.body)
        return "\n\n".join(parts) + "\n"

    def as_html(self) -> str:
        body = "".join(
            f'<p style="margin:0 0 16px">{escape(part)}</p>'
            if isinstance(part, str)
            else part.as_html()
            for part in self.body
        )
        return f"""\
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(self.subject)}</title>
</head>
<body style="margin:0;background:{_BACKGROUND}">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" bgcolor="{_BACKGROUND}">
<tr><td align="center" style="padding:24px 12px">
<!--[if mso]><table role="presentation" width="480" align="center" cellpadding="0" \
cellspacing="0"><tr><td><![endif]-->
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" bgcolor="#ffffff" \
style="max-width:480px;border:1px solid {_BORDER};border-radius:12px;text-align:left">
<tr><td style="padding:24px 24px 8px;{_FONT};font-size:15px;line-height:22px;color:{_TEXT};\
word-break:break-word">
<table role="presentation" cellpadding="0" cellspacing="0" style="margin:0 0 20px"><tr>
<td><img src="cid:{LOGO_ID}" width="32" height="32" alt="" style="display:block"></td>
<td style="padding-left:10px;{_FONT};font-size:16px;font-weight:600;color:{_TEXT}">Sample Hub</td>
</tr></table>
<h1 style="margin:0 0 12px;font-size:20px;line-height:28px;font-weight:600">\
{escape(self.heading)}</h1>
{body}
</td></tr>
</table>
<!--[if mso]></td></tr></table><![endif]-->
</td></tr>
</table>
</body>
</html>
"""
