---
layout: post
title: "From FOIA to a running RPMS"
date: 2026-11-28
author: "OpenRPMS contributors"
excerpt: >-
  How OpenRPMS turns IHS's public release of RPMS into two things you can run: a patched database for sites on InterSystems IRIS, and a container image that runs RPMS anywhere on YottaDB.
  The picture first, then the steps, then where to start.
---

RPMS, the health record and practice management system of the Indian Health Service, is public.
IHS releases it under the Freedom of Information Act, and anyone can download it.
What arrives is a set of parts, though, not a system you can start.
OpenRPMS is the build that puts those parts together, the same way every time, and publishes the result with the evidence that it works.

Here is the picture first, then the procedure step by step, then where to start.

## The picture

### FOIA: the parts IHS publishes

The FOIA release comes in three kinds of piece.
The last complete database IHS released, from March 2021, is a copy of a working RPMS system.
Since then, IHS has published its patches, a new window of them about twice a year, in KIDS, the format every RPMS site uses to take a change.
And there is the source code IHS chose to release.

A current RPMS is that 2021 database with every patch since installed on it, in the order IHS ships them.
That is a lot of patches, with prerequisites that cross packages and years, and desktop installers mixed into the same folders.
The build makes that assembly repeatable, and it produces two releases.

### The IRIS release: a database

IHS runs RPMS on InterSystems IRIS for Health, and the first output is an IRIS database, `IRIS.DAT`, with every patch already installed.
Beside it comes a second, smaller database, the one IHS's practice management application, BPRM, reads.

The IRIS release is for sites and teams that run IRIS already, or that need the engine IHS certifies RPMS on.
You bring the IRIS license, and the release brings RPMS, current through IHS's latest public patch window.
To use it, you download the two databases, check them against their published checksums, and run the build's standup script, which mounts both in an IRIS for Health container under your license and configures them.
The standup takes about five minutes, and ends at the RPMS sign-on.
To try it before you have a license, IRIS for Health Community Edition runs the RPMS database on its own, for evaluation.

### The YottaDB release: an image

YottaDB is an open-source engine for M, the language RPMS is written in.
The second output is a container image that runs the same release on YottaDB, anywhere Docker runs, with no license at all.
One `docker run` starts it, and once the image is on your machine it is ready in under a minute: the terminal sign-on over SSH, TaskMan running in the background, and the brokers that clients connect to.

The image comes in two profiles.
The **demo** profile carries a demo clinic: synthetic patients, staff personas for the clinic's roles, clinics with bookable hours, and a sample site.
It is for learning RPMS, walking a workflow, and testing a client against real answers.
The **base** profile is the same release with none of that demo data.
It is the starting point for something real, a site or a product, which adds its own configuration and its own people.

## Open, so anyone can take part

The YottaDB image is what opens the door.
As [One RPMS, two engines]({{ "/blog/one-rpms-two-engines/" | relative_url }}) puts it, it needs no license, so anyone can run RPMS on their own machine to learn it, test against it or build on it.
A student, a developer writing a new client, or a clinic's IT staff checking an update can each start from the same release, on a laptop.

The build is open in the same spirit.
Each release says what it contains, where every input came from, and how it was checked, in plain files you can read without running anything.
What the build learns about RPMS along the way is written down with its evidence: the defects it finds in the public release, and the fixes it makes for them.
In time, some of that may be useful upstream as well.

## Step by step

Throughout, the build stays as close to stock as it can.
Stock RPMS means IHS's code exactly as released, installed in the order IHS specifies, with nothing changed.
Every place a release departs from that is registered with its reason and its evidence, and a change that proves unnecessary is removed.

1. **Pin the inputs.**
   The 2021 database and every patch window are downloaded and checked against a recorded checksum before anything opens them.
   The build keeps the server side of each window, the KIDS patches and the code tables, and sets the desktop installers aside.
   The current line uses the 2021 database and eleven patch windows, through July 2026.

2. **Name the target.**
   IHS marks each certified version of its health record with a package called BCER.
   A short, hand-written file names the BCER version a release aims at.
   The build reads every patch's declared prerequisites and resolves that target into an exact list of patches, each pinned by checksum, in install order.
   It works this out offline in seconds, and stops if a prerequisite is missing from the set.
   The list, called the lock, is reviewed and committed before anything installs.

3. **Install the patches with KIDS, in IHS's order.**
   The 2021 database is mounted in a stock IRIS for Health container, which converts it to IRIS's format.
   Then KIDS installs the locked patches, window by window, in the order IHS ships them, until nothing is left to install.
   This is the one step that needs an IRIS license, and it takes hours.

4. **Check the certified level.**
   The build goes no further unless the BCER package that marks the target level is installed, every package that level requires is installed and current, and what was installed matches the lock exactly.

5. **Publish the IRIS release.**
   After a licensed standup checks it, the two databases are published, compressed, with their checksums and a provenance record: the inputs, the lock, the engine and the build that made them.

6. **Export for YottaDB.**
   The IRIS database is exported, read-only, as text: every global's data, and every routine.
   That export, called the genesis, is where the YottaDB line starts, and it is pinned by checksum like every other input.

7. **Build the image.**
   The image is built from the genesis.
   The build converts the small share of lines that need it for YottaDB, and counts every one; [One RPMS, two engines]({{ "/blog/one-rpms-two-engines/" | relative_url }}) tells that story.
   It also repairs the defects it has found in the public release, and loads the configuration any clinic needs.

8. **Clear out the donor.**
   The 2021 database is a copy of a live system, called the donor, and the donor's own working state came along with it.
   That means its scheduled jobs and their queue, its mail, its audit history, its leftover scratch data, settings that point at its own disks and paths, and its administrator's account.
   Left in place, that state would act on a new machine: old jobs would start to run, mailboxes would open on another site's history, and audit reports would describe someone else's work.
   The de-donor step removes each piece, with RPMS's own tools wherever they exist.
   The donor's account is retired the way RPMS retires any user: the record stays, because thousands of other records point at it, and it can no longer be used.
   A final check reads everything back, and stops the build if any donor state remains.
   On IRIS, the standup script runs this step as it brings the database up.
   On YottaDB it runs while the image is built, so the image is clean when you pull it.
   The result is the base profile, and the demo profile adds the demo clinic on top.

9. **Test the image the way clients use it.**
   Real clients connect, sign on and get the answers they expect.
   Each demo persona walks the first steps of its work, a patient is registered and read back, and a claim is produced.
   If any check fails, the release stays a draft.

10. **Publish with the evidence.**
    The release goes out with a one-page manifest of what it is and what changed, its provenance, the full list of RPCs it registers and which ones a client can reach, and the record of every check.

Steps 1 to 6 run when there are new IHS patches to install, usually a new window, about twice a year.
Steps 7 to 10 run whenever the build's own code improves, so a fix reaches the next image without waiting for IHS's next window.

Building and running are separate jobs.
The build produces a release and proves what it can about the release itself.
Standing a release up on a particular machine, with its own ports, network, license and people, is a deploy, and a deploy always starts from a published, checksummed release.

## Get started

Start at the [install page]({{ "/install" | relative_url }}).
Its quick start runs the YottaDB demo image with one command and takes you to the RPMS sign-on, and its [hello world]({{ "/install#hello-world" | relative_url }}) makes a first call to RPMS from code.
The same page covers the IRIS path, for a site with its own license, and how a site already running RPMS takes changes by KIDS.

To be plain about today: the build's repository is not public yet, so the release artifacts need permission to download.
Public distribution is planned.
Until then, you can look around without installing anything on the [demo]({{ "/demo" | relative_url }}), and read what a release contains, and what the public files leave out, on [How a release is built]({{ "/build" | relative_url }}).

To ask about access, or to tell us what you would like to build, [start a conversation](https://github.com/openrpms/website/issues/new).
