The login pages of the Fighter Ace web server (web_server.py of 2026-12-15 or later).

  login.html            the login form                              (GET  /login)   {{connected}}  {{in_arena}}  {{flying}}
  login_failed.html     the answer to a wrong name or password      (POST /login)
  welcome.html          the page a pilot lands on after logging in  (GET  /)       {{user}}  {{admin_link}}
  register.html         the 'create account' form                   (GET  /register)
  register_ok.html      the answer to a registration                (POST /register)   {{account}}
  register_failed.html  ... and to one that was refused                                {{error}}

Each file holds the INSIDE of the page. The server puts its page frame around it (the white box and the styles:
classes  card, nav, btn-green, btn-red, btn-yellow  and the plain  h1, input, button, table).

Edit a file, save it, reload the page in the browser - the server reads a changed file again by itself, no restart.

The players-online line on the login page: the three numbers are written in by the server when the page is made, and the
small script under it replaces them every 5 seconds from /ticker.json. Reword or restyle the line as you like, but keep
the three ids (fa-ticker-connected, fa-ticker-in_arena, fa-ticker-flying). The launcher shows these pages in the old
Internet Explorer: keep scripts to plain old JavaScript (no fetch, no JSON, no arrow functions, no .catch) and do not
use frames - a script error there is a dialog box in the pilot's face.

{{user}} and the like are filled in by the server. One it does not know stays on the page as typed.
The forms must keep their field names and addresses:  account_name,  password,  method="POST",  action="/login"
or "/register";  the launch button is  <form method="GET" action="/download">.

A file that is missing, empty, larger than 512 KB or unreadable is replaced by the server's built-in page, so nothing
breaks when a file is deleted. To get a fresh copy of a page: delete the file and run
    python web_server.py --write-pages
beside web_server.py (it writes only the files that are missing).
