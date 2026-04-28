from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterator

from trenchbridge.diagnostics import Diagnostic, error, warning


class MapParseError(ValueError):
    pass


Vec3 = tuple[float, float, float]
Axis = tuple[float, float, float, float]


@dataclass(frozen=True)
class BrushFace:
    plane_points: tuple[Vec3, Vec3, Vec3]
    texture: str
    u_axis: Axis | None = None
    v_axis: Axis | None = None
    rotation: float = 0.0
    scale: tuple[float, float] = (1.0, 1.0)


@dataclass(frozen=True)
class Brush:
    faces: tuple[BrushFace, ...]


@dataclass(frozen=True)
class Entity:
    properties: dict[str, str] = field(default_factory=dict)
    brushes: tuple[Brush, ...] = ()

    @property
    def classname(self) -> str | None:
        return self.properties.get("classname")


@dataclass(frozen=True)
class MapFile:
    path: Path | None
    entities: tuple[Entity, ...]

    @property
    def textures(self) -> set[str]:
        return {
            face.texture
            for entity in self.entities
            for brush in entity.brushes
            for face in brush.faces
        }

    def validate(self) -> list[Diagnostic]:
        diagnostics: list[Diagnostic] = []
        if not self.entities:
            diagnostics.append(error("map contains no entities"))
            return diagnostics
        if self.entities[0].classname != "worldspawn":
            diagnostics.append(warning("first entity is not worldspawn"))
        for entity_index, entity in enumerate(self.entities):
            if not entity.classname:
                diagnostics.append(warning(f"entity {entity_index} has no classname"))
            for brush_index, brush in enumerate(entity.brushes):
                if len(brush.faces) < 4:
                    diagnostics.append(error(f"entity {entity_index} brush {brush_index} has fewer than 4 faces"))
        return diagnostics


_TOKEN_RE = re.compile(
    r'"(?:\\.|[^"\\])*"|//[^\n]*|/\*.*?\*/|[{}()\[\]]|[^\s{}()\[\]"]+',
    re.DOTALL,
)


def parse_map_file(path: Path) -> MapFile:
    return parse_map(path.read_text(encoding="utf-8-sig"), path=path)


def parse_map(text: str, path: Path | None = None) -> MapFile:
    parser = _Parser(_tokenize(text))
    entities: list[Entity] = []
    while parser.peek() is not None:
        entities.append(parser.parse_entity())
    return MapFile(path=path, entities=tuple(entities))


def _tokenize(text: str) -> list[str]:
    tokens: list[str] = []
    for match in _TOKEN_RE.finditer(text):
        token = match.group(0)
        if token.startswith("//") or token.startswith("/*"):
            continue
        if token.startswith('"'):
            token = bytes(token[1:-1], "utf-8").decode("unicode_escape")
        tokens.append(token)
    return tokens


class _Parser:
    def __init__(self, tokens: list[str]) -> None:
        self._tokens = tokens
        self._index = 0

    def peek(self) -> str | None:
        if self._index >= len(self._tokens):
            return None
        return self._tokens[self._index]

    def pop(self) -> str:
        token = self.peek()
        if token is None:
            raise MapParseError("unexpected end of map")
        self._index += 1
        return token

    def expect(self, expected: str) -> None:
        actual = self.pop()
        if actual != expected:
            raise MapParseError(f"expected {expected!r}, got {actual!r}")

    def parse_entity(self) -> Entity:
        self.expect("{")
        properties: dict[str, str] = {}
        brushes: list[Brush] = []
        while self.peek() != "}":
            token = self.peek()
            if token is None:
                raise MapParseError("unterminated entity")
            if token == "{":
                brushes.append(self.parse_brush())
            else:
                key = self.pop()
                value = self.pop()
                properties[key] = value
        self.expect("}")
        return Entity(properties=properties, brushes=tuple(brushes))

    def parse_brush(self) -> Brush:
        self.expect("{")
        faces: list[BrushFace] = []
        while self.peek() != "}":
            if self.peek() is None:
                raise MapParseError("unterminated brush")
            faces.append(self.parse_face())
        self.expect("}")
        return Brush(faces=tuple(faces))

    def parse_face(self) -> BrushFace:
        p1 = self.parse_point()
        p2 = self.parse_point()
        p3 = self.parse_point()
        texture = self.pop()

        if self.peek() == "[":
            u_axis = self.parse_axis()
            v_axis = self.parse_axis()
            rotation = self.parse_float()
            scale = (self.parse_float(), self.parse_float())
        else:
            shift_x = self.parse_float()
            shift_y = self.parse_float()
            rotation = self.parse_float()
            scale = (self.parse_float(), self.parse_float())
            u_axis = (1.0, 0.0, 0.0, shift_x)
            v_axis = (0.0, -1.0, 0.0, shift_y)
        return BrushFace(plane_points=(p1, p2, p3), texture=texture, u_axis=u_axis, v_axis=v_axis, rotation=rotation, scale=scale)

    def parse_point(self) -> Vec3:
        self.expect("(")
        point = (self.parse_float(), self.parse_float(), self.parse_float())
        self.expect(")")
        return point

    def parse_axis(self) -> Axis:
        self.expect("[")
        axis = (self.parse_float(), self.parse_float(), self.parse_float(), self.parse_float())
        self.expect("]")
        return axis

    def parse_float(self) -> float:
        token = self.pop()
        try:
            return float(token)
        except ValueError as exc:
            raise MapParseError(f"expected number, got {token!r}") from exc


def iter_entities_by_class(map_file: MapFile, classname: str) -> Iterator[Entity]:
    for entity in map_file.entities:
        if entity.classname == classname:
            yield entity