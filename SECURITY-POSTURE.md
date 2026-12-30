# SECURITY POSTURE — node-0001

Written 2026-12-23, after a deliberate audit rather than in hope. Every line here
is something you can check with a command, and the "not protected" section is the
point of the document.

## What is exposed, and to whom

```
ss -tlnp        on the node, at any time
```

| Port | Bound to | Reachable from |
|---|---|---|
| 22 sshd | 0.0.0.0 | **the house LAN only** (firewall), key only (sshd) |
| 8090 anvil-web | 0.0.0.0 | **the house LAN only** (firewall), token + HTTPS |
| 8080 llama-server | 127.0.0.1 | the node itself; we reach it through an SSH tunnel |
| 631 cupsd | 127.0.0.1 | nothing of consequence; printing on a headless box is dead weight |

## What is enforced

- **Firewall: inbound default deny.** `nft list ruleset` shows one table, `bickiron`,
  dropping everything except established conversations, loopback, ICMP, and TCP 22
  and 8090 from `192.168.0.0/24`. Loaded at boot by `nftables.service`.
- **SSH: keys only.** `sshd -T | grep passwordauthentication` → `no`. MaxAuthTries
  3, AllowUsers root kevin, root restricted to keys.
- **The model is not on the network.** Loopback only; the console reaches it over
  the SSH tunnel, and the phone console talks to the node, not to the model.
- **The web console needs a token**, generated once, root-only, compared in
  constant time, over HTTPS with a self-signed certificate. Five fixed actions,
  no shell. Every request logged with the remote address.
- **Security updates install themselves.** `unattended-upgrades` active, origins
  limited to Debian and Debian-Security.
- **Everything is recorded, below the software.** Immutable kernel audit of every
  exec, hash-chained copies pulled to another machine every 30 minutes. An
  intruder has to defeat a machine they are not on to erase the record.
- **The agent cannot exceed its fence.** `capabilities.json`: no sudo, no disk
  writes, no reboot, no flashing images, no unattended metal boot — and every use
  and refusal logged.

## What is NOT protected — read this part twice

1. **The router.** **UPnP is off** (confirmed 2026-12-23), which removes the way a
   device on the LAN - or malware on one - can open a port by asking the router.
   Worth checking the router's *port forwarding* list once, by eye, for anything
   added by hand.

   Even so, the firewall is the real barrier and it does not depend on the router:
   ports 22 and 8090 accept connections whose source address is in
   `192.168.0.0/24` **only**. Traffic arriving through a forwarded port carries an
   internet source address, so it is dropped before sshd or the web console ever
   see it. Forwarding the ports would not expose them; it would only produce
   dropped packets and a red case light.
2. **Physical access.** Anyone who can plug in a stick can boot BICKIRON, or any
   Linux, and read the disks. A BIOS password would help; it also fights the
   USB-boot testing this project depends on. Not set, deliberately, and worth
   revisiting.
3. **The token is a key.** It is in the URL you first used, so it is in that
   browser's history. Rotate it by deleting `/etc/anvil/web.token` and restarting
   `anvil-web`. Anyone on the WiFi holding it can ask the model and answer
   capability requests.
4. **Your Windows PC.** It holds the SSH keys, the model, and the audit archive. A
   compromised PC owns all three. Keep it patched; the LM Studio token should be
   rotated (the earlier transcript mentioned a key pasted into a chat).
5. **Nothing shouts yet.** The audit trail records an intrusion, and the firewall
   counts dropped packets, but no service reads those counters and raises an
   alarm. Detection is manual today.
6. **The model itself.** It can read allow-listed web pages and be told to do
   things by them; that is why fetched text is labelled as data and the domain
   list is short. It cannot write outside its workspace, and it cannot widen its
   own capabilities.

## The router, seen by eye — 2026-12-23

The last item that could only be checked by a person: the WAN services page of the
modem, photographed and read.

**Read off the router:** DMZ disabled · DynDNS disabled · **0 UPnP rules** · 7 port
forwarding rules · remote assistance disabled · file server and DLNA disabled.

**The node is not exposed.** All seven forwards point at `192.168.0.252`, which is not
this machine. Nothing on the internet has a route to `192.168.0.233` on any port, so
the two layers behind it have never been asked to do any work from outside:

1. the router forwards nothing here;
2. nftables (`table inet bickiron`, policy **drop**) accepts port 22 and 8090 **only from
   `192.168.0.0/24`**, and counts-and-drops everything else.

Note the table family: `inet`, not `ip`. It filters **IPv6 as well**, which matters
because this node has global IPv6 addresses and IPv6 ignores port forwarding entirely
— a router with no forwards and a host with a global v6 address is still reachable if
nobody filters v6. The catch-all is family-neutral, so all inbound v6 that is not from
the LAN subnet is dropped and counted (`noise 905 packets` at the time of checking).

### What the list did find — on the other machine

The seven rules expose `192.168.0.252` on seven ports to the whole internet:

| port | service | comment |
|---|---|---|
| 28959 tcp/udp | COD4 server | game port; exposed on purpose |
| 9987 udp | TeamSpeak voice | exposed on purpose |
| **10011 tcp** | **TeamSpeak ServerQuery — the admin interface** | **the one to remove.** An admin port with a default account, on the public internet, actively scanned for |
| 30033 tcp | TeamSpeak file transfer | only needed if clients upload files |
| 25565, 19132 tcp/udp | Minecraft Java + Bedrock | exposed on purpose |
| 19133/19233 | Minecraft (second server) | exposed on purpose |

None of that is a fault in this project, and the machine is not mine to change. But it
is the same lesson this document keeps making: the risk on a home network is a service
left open, and the most dangerous of these seven is the one nobody thinks of as a
service — an **admin** port, forwarded because it made the server "work".

## The uncomfortable truth about "hacker swarms"

Home networks are rarely breached by cleverness. They are breached by a service
left open, a password that was guessed, or software that was not updated. This
document closes those three, in that order, and says plainly where the remaining
risk lives: at the router, and at the PC on the other end of the SSH key.

## Checks worth running occasionally

```sh
ss -tlnp                                   # what is listening, and to whom
nft list ruleset                           # what the firewall is enforcing
sshd -T | grep -E 'password|permitroot'    # how anyone can get in
journalctl -u ssh | grep -c 'Failed pass'  # attempts against the door
anvil-requests list                        # what the agent has asked for
cat /srv/bickiron-data/web/access.log | tail  # who has used the phone console
```

## The notice on the door, and why there is no warning sent to the door

2026-12-31, after the owner asked: *"if someone tries to gain access to my network, is it possible for
Striker to send a warning to that port that they have been detected? Without causing further security
vulnerabilities?"*

**There is no warning sent to an attacker, deliberately.** Every reason is about information:

* the firewall **drops** silently (`policy drop`, with counters named `doors` and `noise`), so a scanner
  cannot tell a machine that is not there from a machine that is ignoring them;
* answering anything on a port you do not serve **confirms a live host**, which is the most useful thing a
  scan produces;
* a responder is **new surface, maintained forever**, and becomes the thing that gets attacked;
* a warning tells them they are seen, which a script does not read and a person uses to change technique;
* and active response against a remote host is not a private citizen's to perform - in Australia
  particularly, "hacking back" is an offence even in defence.

**What was added instead: a notice on the door we already have.** `sshd` shows a banner *before
authentication* (`/etc/anvil/ssh-banner.txt`, drop-in `99-banner.conf`), so anyone who connects - the one
audience that has already revealed itself - is told, truthfully, that:

* every connection attempt is recorded in the kernel audit log, which cannot be edited from here;
* a copy leaves this machine every 30 minutes for a computer it holds no credentials for;
* unauthorised access is prohibited.

That is a legal notice and a deterrent, and it creates **no new surface**: nothing new listens, nothing new
parses an attacker's packets, and the file is displayed by sshd itself.

The file is in the tree (`tools/ssh-banner.txt`) and covered by `tools/installed-check.py`, because a notice
that claims what the machine does must not drift from what the machine actually does.

**If the owner wants the confrontation itself**, the safe shape is a *honeyport*: a port nothing legitimate
uses, LAN-only, rate-limited, logging the source, replying once with a terse acknowledgement, never
forwarded from the router and never touching the real services. Not built; specified only.
