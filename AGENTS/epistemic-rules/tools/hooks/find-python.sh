# 훅이 읽어 들이는 조각: Python 3.9 이상을 찾아 py에 넣는다. 부르는 쪽이 hook에 이름을 둔다.
# python3, python, py -3 순으로 고른다. py -3은 단어 분할로 나뉘므로 $py를 따옴표 없이 쓴다.
py=
for c in python3 python "py -3"; do
    if $c -c 'import sys; sys.exit(sys.version_info < (3, 9))' </dev/null >/dev/null 2>&1; then
        py=$c
        break
    fi
done
if [ -z "$py" ]; then
    echo "$hook: Python 3.9 not found. Python 3.9 이상을 찾지 못했다." >&2
    exit 1
fi
