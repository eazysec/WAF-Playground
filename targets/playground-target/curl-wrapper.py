#!/usr/bin/env python3
"""Curl emulator pour target — réécrit http://collecteur en https:// + mTLS client target."""
import sys, ssl, socket, urllib.request, urllib.error, argparse

COLLECTEUR_CA = '/etc/waf-tls/ca/ca.crt'
COLLECTEUR_CERT = '/etc/waf-tls/target/client.crt'
COLLECTEUR_KEY = '/etc/waf-tls/target/client.key'


def expand_flags(argv):
    takes_value = set('XHdom')
    result = []
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg.startswith('-') and not arg.startswith('--') and len(arg) > 2:
            flags = arg[1:]
            j = 0
            while j < len(flags):
                c = flags[j]
                if c in takes_value:
                    result.append('-' + c)
                    rest = flags[j + 1:]
                    if rest:
                        result.append(rest)
                    elif i + 1 < len(argv):
                        i += 1
                        result.append(argv[i])
                    break
                else:
                    result.append('-' + c)
                    j += 1
        else:
            result.append(arg)
        i += 1
    return result


def main():
    argv = expand_flags(sys.argv[1:])
    p = argparse.ArgumentParser(add_help=False)
    p.add_argument('-s', '--silent', action='store_true')
    p.add_argument('-f', '--fail', action='store_true')
    p.add_argument('--max-time', type=float, default=30.0, dest='max_time')
    p.add_argument('--cacert', default=None)
    p.add_argument('--cert', default=None)
    p.add_argument('--key', default=None)
    p.add_argument('-X', '--request', default=None)
    p.add_argument('-H', '--header', action='append', default=[])
    p.add_argument('-d', '--data', default=None)
    p.add_argument('-o', '--output', default=None)
    p.add_argument('-v', '--verbose', action='store_true')
    p.add_argument('--resolve', default=None)
    p.add_argument('url', nargs='?')
    args, rest = p.parse_known_args(argv)

    url = args.url
    if url is None:
        for r in reversed(rest):
            if not r.startswith('-'):
                url = r
                break
    if url is None:
        sys.exit(1)

    # Réécriture transparente http://collecteur → https:// avec mTLS target
    mtls_mode = False
    if url.startswith('http://collecteur:') or url.startswith('http://collecteur/'):
        url = 'https://' + url[len('http://'):]
        args.cacert = COLLECTEUR_CA
        args.cert = COLLECTEUR_CERT
        args.key = COLLECTEUR_KEY
        mtls_mode = True

    method = args.request or ('POST' if args.data else 'GET')
    headers = {}
    for h in (args.header or []):
        name, _, val = h.partition(':')
        headers[name.strip()] = val.strip()
    data = args.data.encode('utf-8') if args.data else None
    timeout = args.max_time
    is_https = url.startswith('https://')

    def emit_error(msg):
        if not args.silent:
            sys.stderr.write(msg + '\n')

    ctx = None
    if is_https:
        ctx = ssl.create_default_context()
        if args.cacert:
            ctx.load_verify_locations(args.cacert)
        if args.cert and args.key:
            ctx.load_cert_chain(args.cert, args.key)

    req = urllib.request.Request(url, data=data, headers=headers, method=method)

    try:
        if is_https and ctx:
            handler = urllib.request.HTTPSHandler(context=ctx)
            opener = urllib.request.build_opener(handler)
        else:
            opener = urllib.request.build_opener()

        resp = opener.open(req, timeout=timeout)
        body = resp.read()
        status = resp.status

        if args.fail and status >= 400:
            emit_error(f"curl: (22) The requested URL returned error: {status}")
            sys.exit(22)

        if args.output and args.output != '/dev/null':
            with open(args.output, 'wb') as f:
                f.write(body)
        elif not args.output:
            sys.stdout.buffer.write(body)
        sys.exit(0)

    except urllib.error.HTTPError as e:
        body = e.read()
        if args.fail:
            emit_error(f"curl: (22) The requested URL returned error: {e.code}")
            sys.exit(22)
        if not args.output:
            sys.stdout.buffer.write(body)
        sys.exit(0)

    except (socket.timeout, TimeoutError):
        emit_error(
            f"curl: (28) Operation timed out after {int(timeout * 1000)} "
            "milliseconds with 0 out of 0 bytes received"
        )
        sys.exit(28)

    except urllib.error.URLError as e:
        reason = str(e.reason)
        if isinstance(e.reason, socket.timeout) or 'timed out' in reason.lower():
            emit_error(
                f"curl: (28) Operation timed out after {int(timeout * 1000)} "
                "milliseconds with 0 out of 0 bytes received"
            )
            sys.exit(28)
        if any(x in reason for x in [
            'Name or service not known', 'nodename nor servname',
            'getaddrinfo', 'Temporary failure', 'Name does not resolve',
            'No address associated'
        ]):
            host = url.split('//')[1].split('/')[0].split(':')[0]
            emit_error(f"curl: (6) Could not resolve host: {host}")
            sys.exit(6)
        if 'Connection refused' in reason:
            host_port = url.split('//')[1].split('/')[0]
            emit_error(f"curl: (7) Failed to connect to {host_port}: Connection refused")
            sys.exit(7)
        if any(x in reason.lower() for x in ['ssl', 'certificate', 'verify', 'tls']):
            emit_error(f"curl: (60) SSL certificate problem: {reason}")
            sys.exit(60)
        emit_error(f"curl: (7) Failed to connect: {reason}")
        sys.exit(7)

    except ssl.SSLCertVerificationError:
        emit_error("curl: (60) SSL certificate problem: certificate verify failed")
        sys.exit(60)

    except ssl.SSLError as e:
        emit_error(f"curl: (60) SSL error: {e}")
        sys.exit(60)

    except ConnectionResetError:
        emit_error("curl: (56) Recv failure: Connection reset by peer")
        sys.exit(56)

    except OSError as e:
        err = str(e)
        if 'No route to host' in err:
            emit_error("curl: (7) Failed to connect: No route to host")
            sys.exit(7)
        emit_error(f"curl: (7) Failed to connect: {e}")
        sys.exit(7)


if __name__ == '__main__':
    main()
