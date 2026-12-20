"""Sky hook for Process F12 revision 106. Only the distant sky stage changes."""

SKY = 'gl_cirrus'
SKY_PROPS = (*range(472,482), *range(857,876), 1037,1038)


def entities(source):
    key = b'"skyname" "sky_trainyard_01"'
    assert source.count(key) == 1
    return source.replace(key, b'"skyname" "' + SKY.encode('ascii') + b'"')


def replacements(v):
    from props import PROP
    version, names, _, n, data = v.parse_props()
    assert version == 10 and n * PROP.size == len(data)
    result = {}
    for i in SKY_PROPS:
        p = PROP.unpack_from(data, i * PROP.size)
        name = names[p[6]]
        assert p[9] == 0 and p[2] > 2568 and p[1] > 4000
        assert '/skycards_forest' in name or '/cliff_wall_' in name
        result[i] = 'hide'
    return result
