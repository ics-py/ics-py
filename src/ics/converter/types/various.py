import itertools
import operator
from collections.abc import Iterable
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, List, Optional, cast

import attr
import dateutil.rrule

from ics import (
    AudioAlarm,
    BaseAlarm,
    CustomAlarm,
    DisplayAlarm,
    EmailAlarm,
    NoneAlarm,
    get_type_from_action,
)
from ics.component import Component
from ics.contentline import Container, ContentLine
from ics.converter.base import AttributeConverter, GenericConverter, sort_converters
from ics.converter.component import ComponentMeta
from ics.rrule import rrule_to_ContentLine
from ics.timezone import TimezoneObservance
from ics.types import ContainerItem, ContextDict, ExtraParams, copy_extra_params
from ics.utils import one
from ics.valuetype.datetime import DatetimeConverter, DatetimeConverterMixin


def unique_justseen(iterable, key=None):
    return map(next, map(operator.itemgetter(1), itertools.groupby(iterable, key)))


def _observance_until(
    line: ContentLine, offset: timedelta, *, to_utc: bool
) -> ContentLine:
    # RFC 5545 section 3.6.5 uses local DTSTART but UTC UNTIL. dateutil
    # needs both in the same frame, using the offset before the transition.
    parts = line.value.split(";")
    for i, part in enumerate(parts):
        key, _, value = part.partition("=")
        if key.upper() != "UNTIL":
            continue
        fmt = "%Y%m%dT%H%M%S"
        if to_utc:
            until = datetime.strptime(value, fmt) - offset
            parts[i] = "UNTIL=" + until.strftime(fmt + "Z")
        elif value.upper().endswith("Z"):
            until = datetime.strptime(value[:-1], fmt) + offset
            parts[i] = "UNTIL=" + until.strftime(fmt)
    return attr.evolve(line, value=";".join(parts))


class RecurrenceConverter(AttributeConverter):
    @property
    def filter_ics_names(self) -> list[str]:
        return ["RRULE", "RDATE", "EXRULE", "EXDATE", "DTSTART"]

    def populate(
        self, component: Component, item: ContainerItem, context: ContextDict
    ) -> bool:
        assert isinstance(item, ContentLine)
        key = (self, "lines")
        lines = context[key]
        if lines is None:
            lines = context[key] = []
        lines.append(item)
        return True

    def post_populate(self, component: Component, context: ContextDict):
        lines = context.pop((self, "lines"))
        if component.NAME in ("STANDARD", "DAYLIGHT"):
            observance = cast(TimezoneObservance, component)
            lines = [
                (
                    _observance_until(line, observance.tzoffsetfrom, to_utc=False)
                    if line.name == "RRULE"
                    else line
                )
                for line in lines
            ]
        lines_str = "".join(line.serialize(newline=True) for line in lines)
        # TODO only feed dateutil the params it likes, add the rest as extra
        tzinfos = context.get(DatetimeConverterMixin.CONTEXT_KEY_AVAILABLE_TZ, {})
        rrule = dateutil.rrule.rrulestr(lines_str, tzinfos=tzinfos, compatible=True)
        rrule._rdate = list(unique_justseen(sorted(rrule._rdate)))  # type: ignore
        rrule._exdate = list(unique_justseen(sorted(rrule._exdate)))  # type: ignore
        self.set_or_append_value(component, rrule)

    def serialize(self, component: Component, output: Container, context: ContextDict):
        value = self.get_value(component)
        if not TYPE_CHECKING:
            assert isinstance(value, dateutil.rrule.rruleset)
        for rrule in itertools.chain(value._rrule, value._exrule):
            if rrule._dtstart is None:
                continue
            # check that the rrule uses the same DTSTART as a possible Timespan(Converter)
            dtstart = context["DTSTART"]
            if dtstart:
                if dtstart != rrule._dtstart:
                    raise ValueError("differing DTSTART values")
            else:
                context["DTSTART"] = rrule._dtstart
                dt_value = DatetimeConverter.serialize(rrule._dtstart, context=context)
                output.append(ContentLine(name="DTSTART", value=dt_value))

        for rrule in value._rrule:
            line = rrule_to_ContentLine(rrule)
            if isinstance(component, TimezoneObservance):
                line = _observance_until(line, component.tzoffsetfrom, to_utc=True)
            output.append(line)
        for exrule in value._exrule:
            cl = rrule_to_ContentLine(exrule)
            cl.name = "EXRULE"
            output.append(cl)
        for rdate in unique_justseen(sorted(value._rdate)):
            output.append(
                ContentLine(name="RDATE", value=DatetimeConverter.serialize(rdate))
            )
        for exdate in unique_justseen(sorted(value._exdate)):
            output.append(
                ContentLine(name="EXDATE", value=DatetimeConverter.serialize(exdate))
            )

    def post_serialize(
        self, component: Component, output: Container, context: ContextDict
    ):
        context.pop("DTSTART", None)


AttributeConverter.BY_TYPE[dateutil.rrule.rruleset] = RecurrenceConverter


class AlarmActionConverter(GenericConverter):
    CONTEXT_FIELD = "ALARM_ACTION"

    @property
    def priority(self) -> int:
        return 1000

    @property
    def filter_ics_names(self) -> list[str]:
        return ["ACTION"]

    def populate(
        self, component: Component, item: ContainerItem, context: ContextDict
    ) -> bool:
        assert isinstance(item, ContentLine)
        assert issubclass(type(component), get_type_from_action(item.value))
        if item.params:
            component.extra_params["ACTION"] = copy_extra_params(item.params)
        return True

    def serialize(self, component: Component, output: Container, context: ContextDict):
        assert isinstance(component, BaseAlarm)
        output.append(
            ContentLine(
                name="ACTION",
                params=cast(ExtraParams, component.extra_params.get("ACTION", {})),
                value=component.action,
            )
        )


class AlarmMeta(ComponentMeta):
    def find_converters(self) -> Iterable[GenericConverter]:
        convs: list[GenericConverter] = [
            c
            for c in (
                AttributeConverter.get_converter_for(a)
                for a in attr.fields(self.component_type)
            )
            if c is not None
        ]
        convs.append(AlarmActionConverter())
        return sort_converters(convs)

    def load_instance(self, container: Container, context: ContextDict | None = None):
        clazz = get_type_from_action(
            one(
                container["ACTION"],
                too_short="VALARM must have exactly one ACTION!",
                too_long="VALARM must have exactly one ACTION, but got {first!r}, {second!r}, and possibly more!",
            ).value
        )
        instance = clazz()
        ComponentMeta.BY_TYPE[clazz].populate_instance(instance, container, context)
        return instance


ComponentMeta.BY_TYPE[BaseAlarm] = AlarmMeta(BaseAlarm)
ComponentMeta.BY_TYPE[AudioAlarm] = AlarmMeta(AudioAlarm)
ComponentMeta.BY_TYPE[CustomAlarm] = AlarmMeta(CustomAlarm)
ComponentMeta.BY_TYPE[DisplayAlarm] = AlarmMeta(DisplayAlarm)
ComponentMeta.BY_TYPE[EmailAlarm] = AlarmMeta(EmailAlarm)
ComponentMeta.BY_TYPE[NoneAlarm] = AlarmMeta(NoneAlarm)
