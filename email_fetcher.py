import imaplib
import email
from email.header import decode_header
import re
from datetime import datetime, timedelta
from dateutil import parser as dateparser


class EmailFetcher:

    def __init__(
        self,
        imap_host,
        imap_port,
        username,
        password,
        keywords=None,
        lookback_days=1
    ):
        self.imap_host = imap_host
        self.imap_port = imap_port
        self.username = username
        self.password = password

        self.keywords = keywords or [
            "deadline",
            "due date",
            "due",
            "submission",
            "submit",
            "assignment",
            "exam",
            "test",
            "project"
        ]

        self.lookback_days = lookback_days

    def _connect(self):
        try:
            mail = imaplib.IMAP4_SSL(
                self.imap_host,
                self.imap_port
            )

            mail.login(
                self.username,
                self.password
            )

            return mail

        except Exception as e:
            print(
                f"[EmailFetcher] IMAP connection failed: {e}"
            )
            return None

    def _decode_subject(self, subject):
        decoded = ""

        for word, charset in decode_header(subject or ""):

            if isinstance(word, bytes):

                try:
                    decoded += word.decode(
                        charset or "utf-8",
                        errors="ignore"
                    )

                except Exception:
                    decoded += word.decode(
                        "utf-8",
                        errors="ignore"
                    )

            else:
                decoded += word

        return decoded.strip()

    def _get_plain_text(self, msg):
        """
        Get only readable plain text.
        HTML is converted to simple text.
        """

        plain_text = ""
        html_text = ""

        if msg.is_multipart():

            for part in msg.walk():

                content_type = part.get_content_type()

                disposition = str(
                    part.get("Content-Disposition")
                )

                if "attachment" in disposition:
                    continue

                try:

                    payload = part.get_payload(
                        decode=True
                    )

                    if not payload:
                        continue

                    charset = (
                        part.get_content_charset()
                        or "utf-8"
                    )

                    text = payload.decode(
                        charset,
                        errors="ignore"
                    )

                    if content_type == "text/plain":

                        plain_text = text

                        break

                    elif content_type == "text/html":

                        html_text = text

                except Exception:
                    continue

        else:

            try:

                payload = msg.get_payload(
                    decode=True
                )

                if payload:

                    charset = (
                        msg.get_content_charset()
                        or "utf-8"
                    )

                    text = payload.decode(
                        charset,
                        errors="ignore"
                    )

                    if msg.get_content_type() == "text/plain":

                        plain_text = text

                    elif msg.get_content_type() == "text/html":

                        html_text = text

            except Exception:
                pass

        if plain_text.strip():
            return plain_text.strip()

        if html_text.strip():

            # Remove scripts
            html_text = re.sub(
                r"<script.*?>.*?</script>",
                " ",
                html_text,
                flags=re.DOTALL | re.IGNORECASE
            )

            # Remove styles
            html_text = re.sub(
                r"<style.*?>.*?</style>",
                " ",
                html_text,
                flags=re.DOTALL | re.IGNORECASE
            )

            # Remove HTML tags
            text = re.sub(
                r"<[^>]+>",
                " ",
                html_text
            )

            # Remove HTML entities
            text = re.sub(
                r"&[a-zA-Z0-9#]+;",
                " ",
                text
            )

            # Clean spaces
            text = re.sub(
                r"\s+",
                " ",
                text
            )

            return text.strip()

        return ""

    def _extract_deadline(self, text):
        """
        Extract a deadline only when a date/time is
        associated with words such as:
        deadline, due, submission, submit, assignment, etc.
        """

        sentences = re.split(
            r"[\n.!?]+",
            text
        )

        for sentence in sentences:

            sentence_lower = sentence.lower()

            relevant_words = [
                "deadline",
                "due date",
                "due",
                "submission",
                "submit",
                "assignment",
                "exam",
                "test",
                "project"
            ]

            if not any(
                word in sentence_lower
                for word in relevant_words
            ):
                continue

            # Date patterns
            date_patterns = [

                r"\b\d{1,2}[-/]\d{1,2}[-/]\d{2,4}\b",

                r"\b\d{4}[-/]\d{1,2}[-/]\d{1,2}\b",

                r"\b\d{1,2}\s+"
                r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)"
                r"[a-z]*\s+\d{2,4}\b",

                r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)"
                r"[a-z]*\s+\d{1,2}"
                r"(?:st|nd|rd|th)?"
                r"(?:,\s*|\s+)"
                r"\d{2,4}\b"
            ]

            # Time pattern
            time_pattern = (
                r"\b\d{1,2}:\d{2}"
                r"\s*(?:AM|PM|am|pm)?\b"
            )

            date_match = None

            for pattern in date_patterns:

                match = re.search(
                    pattern,
                    sentence,
                    re.IGNORECASE
                )

                if match:
                    date_match = match.group(0)
                    break

            time_match = re.search(
                time_pattern,
                sentence,
                re.IGNORECASE
            )

            if not date_match and not time_match:
                continue

            try:

                # If a date exists, parse the whole sentence
                if date_match:

                    deadline = dateparser.parse(
                        sentence,
                        fuzzy=True,
                        default=datetime.now()
                    )

                else:

                    # Only a time was provided
                    deadline = dateparser.parse(
                        time_match.group(0),
                        fuzzy=True,
                        default=datetime.now()
                    )

                if deadline is None:
                    continue

                # If no date was specified, use today's date
                if not date_match:
                    now = datetime.now()

                    deadline = deadline.replace(
                        year=now.year,
                        month=now.month,
                        day=now.day
                    )

                return deadline

            except Exception:
                continue

        return None

    def fetch_deadline_emails(self):

        mail = self._connect()

        if not mail:
            return []

        results = []

        try:

            mail.select("INBOX")

            since_date = (
                datetime.now()
                - timedelta(
                    days=self.lookback_days
                )
            ).strftime("%d-%b-%Y")

            typ, data = mail.search(
                None,
                f'(SINCE "{since_date}")'
            )

            if typ != "OK":
                return []

            for num in data[0].split():

                typ, msg_data = mail.fetch(
                    num,
                    "(RFC822)"
                )

                if typ != "OK":
                    continue

                raw = msg_data[0][1]

                msg = email.message_from_bytes(
                    raw
                )

                subject = self._decode_subject(
                    msg.get("Subject", "")
                )

                body = self._get_plain_text(
                    msg
                )

                combined_text = (
                    subject
                    + "\n"
                    + body
                )

                # Check whether this looks like
                # an assignment/deadline email.
                if not any(
                    keyword.lower()
                    in combined_text.lower()
                    for keyword in self.keywords
                ):
                    continue

                deadline = self._extract_deadline(
                    combined_text
                )

                if deadline is None:
                    continue

                # Ignore old deadlines
                if deadline < (
                    datetime.now()
                    - timedelta(minutes=5)
                ):
                    continue

                # Keep notification message short
                clean_body = re.sub(
                    r"\s+",
                    " ",
                    body
                ).strip()

                snippet = clean_body[:200]

                if len(clean_body) > 200:
                    snippet += "..."

                results.append(
                    (
                        subject,
                        snippet,
                        deadline,
                        num.decode()
                    )
                )

        except Exception as e:

            print(
                f"[EmailFetcher] Error while fetching: {e}"
            )

        finally:

            try:
                mail.logout()

            except Exception:
                pass

        return results