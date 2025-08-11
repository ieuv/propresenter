#!/usr/bin/env python3
"""ProPresenter 7 Presentation Generator con hotkeys, grupos independientes y soporte UTF-8, usando song.json"""

import json
import re
import uuid
from generated import hotKey_pb2, uuid_pb2, slide_pb2, cue_pb2, presentationSlide_pb2, action_pb2, presentation_pb2, \
    graphicsData_pb2

HOTKEY_CODE_MAP = {
    "Verso": 1, "Verso 1": 1, "Verso 2": 19, "Verso 3": 4, "Verso 4": 6, "Verso 5": 7,
    "Coro": 3, "Coro 1": 3, "Coro 2": 24, "Coro 3": 26,
    "Precoro": 16, "Tag": 20,
    "Puente": 2, "Puente 1": 2, "Puente 2": 14, "Puente 3": 13,
    "Intro": 9, "Final": 5, "Outro": 15
}

def make_uuid():
    return str(uuid.uuid4()).upper()

def make_uuid_msg():
    msg = uuid_pb2.UUID()
    msg.string = make_uuid()
    return msg

def escape_rtf(text):
    escaped = ""
    for ch in text:
        code = ord(ch)
        if code < 128:
            if ch in ['\\', '{', '}']:
                escaped += '\\' + ch
            else:
                escaped += ch
        else:
            escaped += f"\\'{code:02x}"
    return escaped

def create_rtf_data(text):
    text = escape_rtf(text)
    rtf_text = text.replace('\n', '\\par\n')
    rtf = (
        "{\\rtf1\\ansi\\ansicpg1252"
        "{\\fonttbl{\\f0\\fnil\\fcharset0 HelveticaNeue;}}"
        "{\\colortbl ;\\red255\\green255\\blue255;}"
        "\\viewkind4\\uc1\\pard\\qc\\f0\\fs144\\cf1 "
        f"{rtf_text}\\par"
        "}"
    )
    return rtf.encode('latin-1')

def create_graphics_element(text):
    element = graphicsData_pb2.Graphics.Element()
    element.uuid.CopyFrom(make_uuid_msg())
    element.bounds.origin.x = 150
    element.bounds.origin.y = 100
    element.bounds.size.width = 1620
    element.bounds.size.height = 880
    element.opacity = 1.0

    for x, y in ((0, 0), (1, 0), (1, 1), (0, 1)):
        pt = element.path.points.add()
        pt.point.x = pt.q0.x = pt.q1.x = x
        pt.point.y = pt.q0.y = pt.q1.y = y

    element.path.shape.type = 1
    element.stroke.enable = True
    element.stroke.width = 3
    element.stroke.color.red = 1.0
    element.stroke.color.green = 1.0
    element.stroke.color.blue = 1.0
    element.stroke.color.alpha = 1.0

    element.text.rtf_data = create_rtf_data(text)
    element.text.vertical_alignment = 1
    element.text.shadow.enable = True
    element.text.shadow.opacity = 0.75
    element.text.shadow.radius = 5
    element.text.shadow.offset = 5
    element.text.shadow.angle = 315
    element.text.chord_pro.enabled = True
    element.text.chord_pro.color.red = 0.993
    element.text.chord_pro.color.green = 0.76
    element.text.chord_pro.color.blue = 0.032
    element.text.chord_pro.color.alpha = 1.0

    attr = element.text.attributes
    attr.font.name = "HelveticaNeue"
    attr.font.family = "Helvetica Neue"
    attr.font.size = 48
    attr.text_solid_fill.red = 1.0
    attr.text_solid_fill.green = 1.0
    attr.text_solid_fill.blue = 1.0
    attr.text_solid_fill.alpha = 1.0

    para = attr.paragraph_style
    para.alignment = 2
    para.line_height_multiple = 1.0
    para.default_tab_interval = 84

    return element

def create_slide(text):
    slide = slide_pb2.Slide()
    slide.uuid.CopyFrom(make_uuid_msg())
    slide.size.width = 1920
    slide.size.height = 1080
    slide.draws_background_color = False
    slide.elements.add().element.CopyFrom(create_graphics_element(text))
    return slide

def create_presentation_slide(text):
    pres_slide = presentationSlide_pb2.PresentationSlide()
    pres_slide.base_slide.CopyFrom(create_slide(text))
    pres_slide.chord_chart.platform = 1
    return pres_slide

def create_action(pres_slide):
    action = action_pb2.Action()
    action.uuid.CopyFrom(make_uuid_msg())
    action.isEnabled = True
    action.type = 11
    action.slide.presentation.CopyFrom(pres_slide)
    return action

def create_cue(name, text, add_hotkey=False):
    cue = cue_pb2.Cue()
    cue.uuid.CopyFrom(make_uuid_msg())
    cue.name = name
    cue.completion_action_type = 1
    cue.isEnabled = True
    cue.actions.add().CopyFrom(create_action(create_presentation_slide(text)))

    if add_hotkey:
        code = HOTKEY_CODE_MAP.get(name)
        if code:
            hotkey = hotKey_pb2.HotKey()
            hotkey.code = code
            hotkey.control_identifier = name
            cue.hot_key.CopyFrom(hotkey)

    return cue

def split_into_slides(text):
    lines = [line.strip() for line in text.split("\n") if line.strip()]
    slides = []
    for i in range(0, len(lines), 2):
        slides.append("\n".join(lines[i:i + 2]))
    return slides

def parse_lyrics_to_sections(lyrics):
    sections = {}
    current_section = None
    buffer = []
    for line in lyrics.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("[") and line.endswith("]"):
            if current_section and buffer:
                sections[current_section] = "\n".join(buffer)
                buffer = []
            current_section = line[1:-1]
        else:
            buffer.append(line)
    if current_section and buffer:
        sections[current_section] = "\n".join(buffer)
    return sections

def parse_structure(structure_str):
    parts = [part.strip() for part in structure_str.split(",")]
    expanded = []
    pattern = re.compile(r"(.+?)(?: x(\d+))?$", re.IGNORECASE)
    for part in parts:
        m = pattern.match(part)
        if m:
            name = m.group(1)
            count = int(m.group(2)) if m.group(2) else 1
            for _ in range(count):
                expanded.append(name)
    return expanded

def create_presentation_from_json(json_path):
    with open(json_path, "r", encoding="utf-8") as f:
        song = json.load(f)

    lyrics = song["lyrics"]
    structure = song.get("structure", "")
    title = song.get("title", "Untitled")
    artist = song.get("artist", "")

    sections_lyrics = parse_lyrics_to_sections(lyrics)
    structure_list = parse_structure(structure)

    pres = presentation_pb2.Presentation()
    pres.application_info.platform = 1
    pres.application_info.application = 1
    pres.application_info.application_version.major_version = 19
    pres.application_info.application_version.minor_version = 0
    pres.application_info.application_version.patch_version = 1
    pres.application_info.application_version.build = "318767361"
    pres.uuid.CopyFrom(make_uuid_msg())
    pres.name = title
    pres.ccli.song_title = title
    pres.ccli.author = artist
    pres.ccli.display = True
    pres.chord_chart.platform = 1

    cue_uuid_map = {}

    # Crear cues para cada sección con slides max 2 líneas
    for section_name in sections_lyrics:
        text = sections_lyrics[section_name]
        slides = split_into_slides(text)
        cue_uuids = []
        for idx, slide_text in enumerate(slides):
            cue = create_cue(section_name, slide_text, add_hotkey=(idx == 0))
            pres.cues.add().CopyFrom(cue)
            cue_uuids.append(cue.uuid.string)
        cue_uuid_map[section_name] = cue_uuids

    # Crear grupos por sección (antes del arrangement)
    for section_name in set(structure_list):
        group = presentation_pb2.Presentation.CueGroup()
        group.group.uuid.CopyFrom(make_uuid_msg())
        group.group.name = section_name
        group.group.color.green = 0.466666669
        group.group.color.blue = 0.8
        group.group.color.alpha = 1.0
        group.group.application_group_identifier.CopyFrom(make_uuid_msg())
        cue_ids = cue_uuid_map.get(section_name, [])
        for cue_id in cue_ids:
            uuid_msg = uuid_pb2.UUID()
            uuid_msg.string = cue_id
            group.cue_identifiers.append(uuid_msg)
        pres.cue_groups.add().CopyFrom(group)

    # Crear arrangement "Unida" con orden correcto
    arrangement = presentation_pb2.Presentation.Arrangement()
    arrangement.uuid.CopyFrom(make_uuid_msg())
    arrangement.name = "Unida"

    # Aquí agregamos referencias a los grupos (no a cues individuales)
    # Mapeamos sección -> UUID grupo
    group_map = {group.group.name: group.group.uuid for group in pres.cue_groups}

    for section_name in structure_list:
        if section_name in group_map:
            arrangement.group_identifiers.append(group_map[section_name])
        else:
            print(f"⚠️ Grupo '{section_name}' no encontrado para arrangement")

    pres.arrangements.add().CopyFrom(arrangement)

    # Seleccionar arrangement por defecto
    pres.selected_arrangement.CopyFrom(arrangement.uuid)

    pres.timeline.duration = 600.0

    return pres

def save_presentation(pres, filename):
    with open(filename, "wb") as f:
        data = pres.SerializeToString()
        f.write(data)
    return data

def main():
    with open("song.json", "r", encoding="utf-8") as f:
        song = json.load(f)
    pres = create_presentation_from_json("song.json")
    title = song.get("title", "Untitled")
    filename = f"{title}.pro"
    data = save_presentation(pres, filename)
    print(f"✅ Archivo creado: {filename} ({len(data)} bytes)")

if __name__ == "__main__":
    main()
