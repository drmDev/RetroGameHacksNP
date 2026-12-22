#!/bin/sh
# iosites.py output grouped: one line per I/O-touching routine (the last call in its chain), per entry.
# usage: iogroup.sh <rom> <codemap.tsv> <stop list> <entry>...
rom=$1; map=$2; stop=$3; shift 3
python "$(dirname "$0")/iosites.py" "$rom" "$map" "$@" --stop "$stop" |
awk '/^==/{print; delete s; next} {i=index($0,"via "); ch=substr($0,i+4); n=split(ch,p," > "); r=p[n]; if(!(r in s)){s[r]=1; print "   " $1 "  " $2 " " $3 "   <- " ch}}'
