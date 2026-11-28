---
layout: post
title: "One RPMS, two engines"
date: 2026-11-27
author: "OpenRPMS contributors"
excerpt: >-
  RPMS runs on InterSystems IRIS, the engine IHS uses, and on YottaDB, an open-source engine.
  Here is how the build carries the same FOIA code to both, and counts every line it changes.
---

RPMS, the health record and practice management system of the Indian Health Service, is written in M.
M is a standard language, and more than one engine runs it.
Every OpenRPMS release is built twice from the same public FOIA code: once for InterSystems IRIS, and once for YottaDB.
Here is why, what has to change between the two, and how the build keeps those changes small, automatic and counted.

## Why two engines

IHS runs RPMS on InterSystems IRIS, and IRIS is the engine IHS certifies RPMS on.
Our IRIS build follows IHS as closely as we can make it: the FOIA database, then IHS's patches, installed in the order IHS ships them.

YottaDB is an open-source M engine, built on GT.M, which has a long record of running VistA, the VA system RPMS descends from.
It needs no license, so anyone can run RPMS on their own machine to learn it, test against it or build on it.
Two engines widen the circle of people who can take part, without asking anyone to leave the engine they run.

## A short primer

M, also called MUMPS, is a programming language and a database in one.
A program is a *routine*, a file of short, dense lines.
Data lives in *globals*: trees of keys and values kept on disk.
`^DPT(123,0)` is the patient with record number 123, and the keys inside the parentheses are called *subscripts*.

An *engine* is the product that runs M: it compiles routines, stores globals, and handles files, network connections, errors and locks.
IRIS and YottaDB both run standard M.
Each also adds extensions of its own, and makes its own choices where the standard leaves room.

So the same line can behave differently on each.
Stock RPMS files an encounter diagnosis by looking up the patient's problem list under the diagnosis's SNOMED CT code.
Once, a test client sent no code, so the lookup used an empty subscript.
IRIS refuses an empty subscript in a global, so it stopped with an error.
YottaDB, as our build had configured it, accepted it and carried on.
Nothing in RPMS was wrong: the client was, and IRIS said so.

That case shaped a rule the build follows: every engine setting that affects behaviour defaults to what IRIS does.
IHS wrote and tested RPMS on IRIS and on Caché before it, so IRIS's behaviour is the one RPMS expects.
Our YottaDB build now refuses empty subscripts too.

*Stock* RPMS means IHS's code exactly as released, installed in the order IHS specifies, with nothing changed.
The principle is to stay as stock as possible, and to write down every place we don't, with its reason and its evidence.
A change that turns out to be unnecessary is removed, and that removal counts as much as a fix.

## What "dialect" means

Every change the YottaDB build makes to a stock line is one of four kinds.
Here is a real line of each, from the build's ledger: IHS's text first, then what the YottaDB image runs.

**Dialect: the same meaning, in a spelling both engines accept.**
`NEW` gives a routine its own fresh copy of the variables it names.
IRIS accepts a name listed twice.
YottaDB compiles it with a warning that would show on a terminal user's screen, so the build lists each name once (`AGED1`, Patient Registration):

```
 N DIC,DA,DIC,X,Y,OIEN,NIEN
 N DIC,DA,X,Y,OIEN,NIEN
```

**Platform: the engine's own services differ.**
Each engine has its own way for a network session to learn which port it answered on (`BMXRPC10`, its comment trimmed):

```
 S PORT=+$P($P,"|",3) I 'PORT Q
 S PORT=+$ZSOCKET($P,"LOCALPORT",0) I 'PORT Q
```

**Missing function: an IRIS built-in that YottaDB does not have.**
IRIS's `$ORDER` can return the next key and its value in one call.
YottaDB's takes two arguments, so the call goes to `ZSHIM`, a small routine of ours that computes the same answer (`BSDX25`, appointment check-in):

```
 . F  S CNT=$O(APIERR(CNT),1,ERR) Q:CNT=""  S BSDXI=BSDXI+1 D ERR(ERR)
 . F  S CNT=$$ORD3^ZSHIM("APIERR(CNT)",1,.ERR) Q:CNT=""  S BSDXI=BSDXI+1 D ERR(ERR)
```

Each shim is measured against IRIS and rated, from exact to no equivalent.

**Omitted: code only IRIS can run.**
A few IHS features are written as IRIS class definitions in ObjectScript rather than as M routines; C-CDA document export is one.
YottaDB cannot run them, so those features are absent from the YottaDB build, and the ledger records each class file it leaves out.

## Automatic, and counted

The build makes these changes itself, every time it builds the image.
No one edits IHS's routines by hand.

It reaches for an engine setting first, and leaves IHS's text alone wherever a setting can make YottaDB behave as IRIS does.
For example, IHS often uses `DO` to call a routine written to return a value, and the value is simply dropped; IRIS allows that, and YottaDB, by default, does not.
One setting, `ydb_zquit_anyway`, matches IRIS, and it let the build retire more than a dozen of its own routine overrides.
Each setting is tested against IRIS's answer on every release.

What no setting can bridge becomes a mechanical rule, a *pass*, that rewrites one pattern wherever it appears.
Every line a pass or an override changes lands in the routine ledger, with IHS's text, the YottaDB text, the kind of change and what made it.
A release that carries a changed line the ledger cannot explain fails its gate.

As of the November 2026 build, IHS's side is 67,011 routine files and 16,188,924 lines.
The YottaDB build changes 7,668 of those lines, in 1,872 routines: about one line in 2,100.
Every other line runs exactly as IHS shipped it, apart from 541 lines that both builds change alike, which are not engine differences.

| Kind | Lines changed | Most of it |
|---|---|---|
| Dialect | 4,115 | a name listed twice in one `NEW` (2,358) and labels that begin with a digit (1,605) |
| Platform | 1,619, plus 166 routines taken whole | the Kernel's file, device and job layer, much of it the Kernel's own GT.M code from FOIA |
| Missing function | 1,245 | IRIS's `$Z` variables and functions, then calls into IRIS classes |
| Omitted | 511 class files | IRIS class definitions, which YottaDB cannot run |

The other 689 lines either combine kinds on one line, or are fixes of ours rather than engine differences.

Those four kinds are the *conversion*: what it takes to run IHS RPMS as released on another engine.
They owe nothing upstream, and we expect the count to shrink as settings retire passes.
A defect in IHS's code is a different class, because it fails on any engine: it is confirmed on IRIS and noted for IHS, and its fix is meant to ship as a KIDS patch.

## A fresh example: TROLLBACK

A scheduler, in the Windows scheduling client, asks to restore a cancelled appointment that turns out not to be on file.
IHS's routine finds no such appointment, rolls back its transaction, and calls its error routine, which rolls back again (`BSDX08`):

```
 I '$D(^BSDXAPPT(BSDXAPTID,0)) TROLLBACK  D ERR(BSDXI+1,"Invalid Appointment ID") Q
 ...
ERR(BSDXI,BSDXERR) ;Error processing
 S BSDXI=BSDXI+1
 S BSDXERR=$TR(BSDXERR,"^","~")
 TROLLBACK
```

On YottaDB, the second `TROLLBACK` stopped with an error, because no transaction was open, so the scheduler would have seen a server error instead of the reason.
Before deciding anything, we ran the same call on IRIS: it answered "Invalid Appointment ID", because there a `TROLLBACK` with nothing to roll back does nothing.
IHS's code does what IHS meant on the engine IHS runs, so this is a dialect difference, not a defect to report.

The approach, decided on November 27, is one mechanical rule in the conversion:

```
 TROLLBACK
 TROLLBACK:$TLEVEL
```

`$TLEVEL` counts the open transactions, and the `:$TLEVEL` condition runs the command only when there is one: the meaning IRIS already gives the bare command.
Like every rule, it will be counted in the ledger as dialect.
It is not built yet.
It is done when the same call answers "Invalid Appointment ID" on YottaDB, and a scan reports how many stock routines the rule touches.

## See it yourself

The [install page]({{ "/install" | relative_url }}) has the quick start: one `docker run` brings up RPMS on YottaDB with the demo clinic, TaskMan and the terminal.
The public image is coming soon, and the command is on the page now.
The page also describes the IRIS path, which runs the same release with your own license, and lists what each engine includes.
For the short version, see [two engines, one FOIA]({{ "/architecture" | relative_url }}#two-engines); to look around without installing anything, [try the demo]({{ "/demo" | relative_url }}).

If you write M, the advice is short: write standard M, and you will rarely meet the conversion.
If you find a line that behaves differently on the two engines, we would like to hear about it, and the install page says [where to raise it]({{ "/install" | relative_url }}#help).
