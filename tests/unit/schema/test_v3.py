import json
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st
from pydantic import BaseModel, ValidationError

from ddbj_record.schema.v3 import (
    Attribute,
    DdbjRecord,
    Entry,
    LocusTagPrefix,
    Organism,
    Person,
    Project,
    ProjectTarget,
    Provenance,
    Publication,
    RelationSource,
    RelationTarget,
    Sample,
    Sequences,
    StructuredComment,
)

RECORDS_DIR = Path(__file__).resolve().parents[2].joinpath("fixtures", "v3", "records")


def _record_paths() -> list[Path]:
    return sorted(RECORDS_DIR.glob("*.json"))


# === fixture parsing ===
# 全 fixture がモデルを通ること。スキーマを変えて fixture を直し忘れる（あるいはその逆）を
# 落とすための土台で、個別の性質はこの下で確かめる。


@pytest.mark.parametrize("path", _record_paths(), ids=lambda p: p.stem)
def test_v3_record_fixture_parses(path: Path) -> None:
    with path.open("r", encoding="utf-8") as f:
        record = DdbjRecord.model_validate(json.load(f))
    assert record.schema_version == "v3"


def _unknown_keys(value: Any, path: str) -> list[str]:
    """モデルの中で、型に無いキーに入った値の場所を集める。Provenance は型に無いキーを持つのが前提なので見ない。"""
    if isinstance(value, BaseModel):
        found = [] if isinstance(value, Provenance) else [f"{path}.{key}" for key in value.model_extra or {}]
        for name in type(value).model_fields:
            found.extend(_unknown_keys(getattr(value, name), f"{path}.{name}"))
        return found
    if isinstance(value, list):
        return [found for i, item in enumerate(value) for found in _unknown_keys(item, f"{path}[{i}]")]
    if isinstance(value, dict):
        return [found for key, item in value.items() for found in _unknown_keys(item, f"{path}.{key}")]
    return []


@pytest.mark.parametrize("path", _record_paths(), ids=lambda p: p.stem)
def test_v3_record_fixture_has_no_unknown_keys(path: Path) -> None:
    # 型に無いキーも読めるので、読めるだけでは型と fixture のずれに気づけない。型からフィールドを消して
    # fixture を直し忘れると、その値が型に無いキーとして残り、ここで落ちる。
    with path.open("r", encoding="utf-8") as f:
        record = DdbjRecord.model_validate(json.load(f))
    assert _unknown_keys(record, "record") == []


# === Attribute.name ===
#
# 名前の無い属性は何の値かが分からず、検証も表示もしようがない。
# 正規化は前後の空白を落とすので、空白だけの名前も同じ扱いにする。


def test_attribute_with_a_name_is_valid() -> None:
    attribute = Attribute.model_validate({"name": "collection_date", "value": "2025-01-01"})

    assert attribute.name == "collection_date"


def test_attribute_name_is_required() -> None:
    with pytest.raises(ValidationError):
        Attribute.model_validate({"value": "2025-01-01"})


@pytest.mark.parametrize("name", ["", " ", "\t", "  \n "])
def test_attribute_name_must_not_be_blank(name: str) -> None:
    with pytest.raises(ValidationError):
        Attribute.model_validate({"name": name, "value": "2025-01-01"})


def test_a_name_with_surrounding_spaces_is_still_a_name() -> None:
    # 前後の空白は正規化で落ちるが、名前そのものは残る。拒否する理由は無い。
    assert Attribute.model_validate({"name": " depth ", "value": "10"}).name == " depth "


def test_a_nameless_attribute_fails_the_whole_record() -> None:
    record = {
        "schema_version": "v3",
        "samples": [{"alias": "s1", "attributes": [{"value": "10 m"}]}],
    }

    with pytest.raises(ValidationError) as excinfo:
        DdbjRecord.model_validate(record)

    locations = [error["loc"] for error in excinfo.value.errors()]

    assert ("samples", 0, "attributes", 0, "name") in locations


def test_the_json_schema_requires_the_name() -> None:
    schema = Attribute.model_json_schema()

    assert "name" in schema["required"]
    assert schema["properties"]["name"]["pattern"] == r"\S"


def test_sample_keeps_its_named_attributes() -> None:
    sample = Sample.model_validate({"attributes": [{"name": "depth", "value": "10", "unit": "m"}]})

    assert sample.attributes is not None
    assert sample.attributes[0].unit == "m"


# === locus_tag_prefix ===


def test_locus_tag_prefix_carries_the_biosample_it_was_declared_with() -> None:
    project = Project.model_validate({"locus_tag_prefix": [{"prefix": "HSM01", "biosample_id": "SAMD00123456"}]})
    assert project.locus_tag_prefix is not None
    assert project.locus_tag_prefix[0].biosample_id == "SAMD00123456"


def test_locus_tag_prefix_biosample_id_is_optional() -> None:
    # Trad は prefix と対になる BioSample を持たない。
    prefix = LocusTagPrefix.model_validate({"prefix": "ECK12"})
    assert prefix.biosample_id is None


def test_locus_tag_prefix_rejects_a_bare_string() -> None:
    # v3 の途中まで list[str] だったので、古い形が黙って通らないことを固定しておく。
    with pytest.raises(ValidationError):
        Project.model_validate({"locus_tag_prefix": ["ECK12"]})


# === "other" の説明 ===


def test_target_carries_the_description_for_other_choices() -> None:
    target = ProjectTarget.model_validate(
        {
            "sample_scope": "eOther",
            "description": "Environmental mat communities.",
            "method": "eOther",
            "method_description": "In-house enrichment.",
            "data_types": ["eOther"],
            "data_type_descriptions": {"eOther": "Community composition tables."},
        }
    )
    assert target.description is not None
    assert target.method_description is not None
    assert target.data_type_descriptions == {"eOther": "Community composition tables."}


def test_umbrella_subtype_carries_its_description() -> None:
    project = Project.model_validate(
        {
            "project_type": "umbrella",
            "umbrella_subtype": "eOther",
            "umbrella_subtype_description": "A programme-level grouping.",
        }
    )
    assert project.umbrella_subtype_description == "A programme-level grouping."


# === organism.taxonomy_id ===
#
# 元の形式 (XML / TSV) では文字列で、登録者は前ゼロ・空・"not applicable" も書く。
# それを指摘するのはルールなので、型は書かれたままの文字列を持つ。


@pytest.mark.parametrize("value", ["9606", "009606", "", "not applicable", " 9606 "])
def test_organism_taxonomy_id_as_written_is_kept(value: str) -> None:
    assert Organism.model_validate({"taxonomy_id": value}).taxonomy_id == value


@given(st.integers())
def test_organism_taxonomy_id_as_a_number_is_rejected(value: int) -> None:
    with pytest.raises(ValidationError):
        Organism.model_validate({"taxonomy_id": value})


# === relations の index ===
#
# accession が無く alias も重なるオブジェクトは、その種類の list で同じ alias を持つものの中での位置 (0 始まり) で指す。
# 起点 (RelationSource) と相手 (RelationTarget、pool.members[].sample) で同じ規則にする。


@given(st.integers(min_value=0))
def test_relation_index_non_negative_is_accepted(index: int) -> None:
    assert RelationSource.model_validate({"type": "sample", "index": index}).index == index
    assert RelationTarget.model_validate({"db": "sample", "index": index}).index == index


@given(st.integers(max_value=-1))
def test_relation_source_index_negative_is_rejected(index: int) -> None:
    with pytest.raises(ValidationError):
        RelationSource.model_validate({"type": "sample", "index": index})


@given(st.integers(max_value=-1))
def test_relation_target_index_negative_is_rejected(index: int) -> None:
    with pytest.raises(ValidationError):
        RelationTarget.model_validate({"db": "sample", "index": index})


def test_pool_member_sample_with_index_points_among_samples_sharing_an_alias() -> None:
    # GEA の SDRF には、名前が同じで値の違う Source がある。別の sample にし、位置で指す。
    record = DdbjRecord.model_validate(
        {
            "schema_version": "v3",
            "samples": [
                {"alias": "PDAC3", "attributes": [{"name": "sample_name", "value": "PDAC3_Scr"}]},
                {"alias": "PDAC3", "attributes": [{"name": "sample_name", "value": "PDAC3_MNX1KD"}]},
            ],
            "experiments": [
                {"alias": "a1", "pool": {"members": [{"sample": {"db": "sample", "id": "PDAC3", "index": 1}}]}},
            ],
        }
    )

    assert record.experiments is not None
    assert record.experiments[0].pool is not None
    assert record.experiments[0].pool.members is not None
    sample = record.experiments[0].pool.members[0].sample
    assert sample is not None
    assert sample.index == 1


def test_pool_member_sample_with_negative_index_fails_the_whole_record() -> None:
    record = {
        "schema_version": "v3",
        "experiments": [{"pool": {"members": [{"sample": {"db": "sample", "id": "PDAC3", "index": -1}}]}}],
    }

    with pytest.raises(ValidationError) as excinfo:
        DdbjRecord.model_validate(record)

    locations = [error["loc"] for error in excinfo.value.errors()]

    assert ("experiments", 0, "pool", "members", 0, "sample", "index") in locations


# === projects ===
#
# SRA の STUDY_SET も BioProject XML も project を繰り返せる。1 つの submission を 1 つの record のまま
# 持てるように list にし、いくつまで許すかは ddbj-validator のルールで決める。


def test_projects_keep_every_study_of_a_submission_in_order() -> None:
    record = DdbjRecord.model_validate(
        {
            "schema_version": "v3",
            "submission": {"accession": "SRA002148"},
            "projects": [{"accession": "SRP000285"}, {"accession": "SRP019355"}],
        }
    )

    assert record.projects is not None
    assert [project.accession for project in record.projects] == ["SRP000285", "SRP019355"]


def test_projects_given_as_a_single_object_is_rejected() -> None:
    with pytest.raises(ValidationError):
        DdbjRecord.model_validate({"schema_version": "v3", "projects": {"accession": "PRJDB1"}})


# === 配列の論文・secondary accession・CONTIG・PRIMARY ===
#
# flat file の REFERENCE、ACCESSION 行の 2 つ目以降、CONTIG、PRIMARY の置き場。


def test_publications_of_the_sequences_and_of_an_entry_are_kept_apart() -> None:
    sequences = Sequences.model_validate(
        {
            "publications": [{"title": "common", "location": "sites"}],
            "entries": [
                {"alias": "e1", "publications": [{"title": "only e1", "location": "bases 1 to 660"}]},
                {"alias": "e2"},
            ],
        }
    )

    assert sequences.publications is not None
    assert [(p.title, p.location) for p in sequences.publications] == [("common", "sites")]
    assert sequences.entries is not None
    assert [[(p.title, p.location) for p in entry.publications or []] for entry in sequences.entries] == [
        [("only e1", "bases 1 to 660")],
        [],
    ]


def test_publication_type_is_a_value_not_a_list() -> None:
    assert Publication.model_validate({"type": "thesis"}).type == "thesis"
    assert Publication.model_validate({}).type is None

    with pytest.raises(ValidationError):
        Publication.model_validate({"type": ["thesis", "book"]})


def test_the_wgs_set_of_a_con_entry_is_a_relation() -> None:
    record = DdbjRecord.model_validate(
        {
            "schema_version": "v3",
            "sequences": {"entries": [{"accession": "DG000121", "contig": "join(LD726224:1..293438)"}]},
            "relations": [
                {
                    "type": "part_of",
                    "source": {"type": "entry", "accession": "DG000121"},
                    "target": {"db": "insdc", "id": "BFBW01000000"},
                }
            ],
        }
    )

    assert record.sequences is not None and record.sequences.entries is not None
    assert record.sequences.entries[0].identifiers is None
    assert record.relations is not None
    assert (record.relations[0].target.db, record.relations[0].target.id) == ("insdc", "BFBW01000000")


def test_entry_keeps_its_secondary_accessions_in_order() -> None:
    entry = Entry.model_validate(
        {
            "accession": "AB000001",
            "identifiers": [{"type": "secondary", "value": "D00001"}, {"type": "secondary", "value": "D00002"}],
        }
    )

    assert entry.identifiers is not None
    assert [(i.type, i.value) for i in entry.identifiers] == [("secondary", "D00001"), ("secondary", "D00002")]


def test_entry_built_from_other_entries_has_a_contig_and_no_sequence() -> None:
    entry = Entry.model_validate({"contig": "join(BAAA01000001:1..5000,gap(100))"})

    assert entry.contig == "join(BAAA01000001:1..5000,gap(100))"
    assert entry.sequence is None


def test_entry_contig_given_as_a_list_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Entry.model_validate({"contig": ["BAAA01000001:1..5000", "gap(100)"]})


def test_tpa_primary_rows_are_kept_in_order() -> None:
    entry = Entry.model_validate(
        {
            "tpa_primary": [
                {
                    "span": "1-244",
                    "primary_identifier": "AABS01000685.1",
                    "primary_span": "29113-29356",
                    "complement": True,
                },
                {"span": "245-377", "primary_identifier": "TI123456789", "primary_span": "1-133"},
            ]
        }
    )

    assert entry.tpa_primary is not None
    assert [(row.span, row.primary_identifier, row.complement) for row in entry.tpa_primary] == [
        ("1-244", "AABS01000685.1", True),
        ("245-377", "TI123456789", None),
    ]


def test_tpa_primary_complement_omitted_and_false_are_both_read() -> None:
    entry = Entry.model_validate({"tpa_primary": [{"span": "1-10"}, {"span": "11-20", "complement": False}]})

    assert entry.tpa_primary is not None
    assert [row.complement for row in entry.tpa_primary] == [None, False]


def test_tpa_primary_complement_written_as_the_flat_file_letter_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Entry.model_validate({"tpa_primary": [{"span": "1-244", "complement": "c"}]})


def test_structured_comments_of_an_entry_are_separate_from_those_of_the_sequences() -> None:
    sequences = Sequences.model_validate(
        {
            "structured_comments": [
                {"tagset_id": "Genome-Annotation-Data", "fields": {"Annotation Pipeline": "DFAST"}}
            ],
            "entries": [
                {
                    "structured_comments": [
                        {
                            "tagset_id": "Assembly-Data",
                            "fields": {"Coverage": "1523x", "Sequencing Technology": "Illumina"},
                        }
                    ]
                },
                {},
            ],
        }
    )

    assert sequences.structured_comments is not None
    assert sequences.structured_comments[0].tagset_id == "Genome-Annotation-Data"
    assert sequences.entries is not None
    assert [[c.fields for c in entry.structured_comments or []] for entry in sequences.entries] == [
        [{"Coverage": "1523x", "Sequencing Technology": "Illumina"}],
        [],
    ]


def test_a_structured_comment_keeps_the_order_of_its_fields_and_its_place_among_the_comments() -> None:
    comment = StructuredComment.model_validate(
        {
            "tagset_id": "Genome-Assembly-Data",
            "fields": {"Assembly Method": "Newbler v. 2.9", "Finishing Goal": "Noncontiguous Finished"},
            "field_order": ["Finishing Goal", "Assembly Method"],
            "after": 0,
        }
    )

    assert comment.field_order == ["Finishing Goal", "Assembly Method"]
    assert comment.after == 0
    assert not comment.model_extra

    plain = StructuredComment.model_validate({"tagset_id": "Genome-Assembly-Data", "fields": {"Assembly Method": "x"}})

    assert plain.field_order is None
    assert plain.after is None

    with pytest.raises(ValidationError):
        StructuredComment.model_validate({"after": -1})


def test_entry_keywords_are_separate_from_the_keywords_of_the_sequences() -> None:
    sequences = Sequences.model_validate({"keywords": ["WGS"], "entries": [{"keywords": ["HTG"]}]})

    assert sequences.keywords == ["WGS"]
    assert sequences.entries is not None
    assert sequences.entries[0].keywords == ["HTG"]


def test_submitters_of_an_entry_are_separate_from_those_of_the_submission() -> None:
    # セットの中で登録者の違う entry は、自分の登録者を持つ。持たない entry は submission のものに従う。
    record = DdbjRecord.model_validate(
        {
            "submission": {"submitters": [{"abbreviation": "Mishima,H.", "role": "contact"}]},
            "sequences": {
                "entries": [
                    {"alias": "contig_001"},
                    {
                        "alias": "contig_002",
                        "submitters": [
                            {"abbreviation": "Tojo,M.", "role": "contact"},
                            {"abbreviation": "Mishima,H.", "role": "submitter"},
                        ],
                    },
                ]
            },
        }
    )
    assert record.submission is not None
    assert record.sequences is not None
    assert record.sequences.entries is not None
    first, second = record.sequences.entries
    assert first.submitters is None
    assert second.submitters is not None
    assert [person.abbreviation for person in second.submitters] == ["Tojo,M.", "Mishima,H."]
    assert record.submission.submitters is not None
    assert [person.abbreviation for person in record.submission.submitters] == ["Mishima,H."]


def test_a_person_says_which_of_their_contact_details_are_disclosed() -> None:
    person = Person.model_validate(
        {
            "abbreviation": "Mishima,H.",
            "role": "contact",
            "email": "mishima@ddbj.nig.ac.jp",
            "phone": "000-000-0000",
            "phone_extension": "123",
            "fax": "000-000-0001",
            "disclosed": ["email", "phone"],
        }
    )

    assert person.disclosed == ["email", "phone"]
    assert (person.phone, person.phone_extension, person.fax) == ("000-000-0000", "123", "000-000-0001")


def test_contact_details_are_not_disclosed_unless_said() -> None:
    person = Person.model_validate({"abbreviation": "Mishima,H.", "email": "mishima@ddbj.nig.ac.jp"})

    assert person.disclosed is None


@pytest.mark.parametrize("disclosed", [[], ["orcid"], ["email", "url"], ["E-mail"], ["email", "email"], [""]])
def test_disclosed_names_as_written_are_kept(disclosed: list[str]) -> None:
    # 書ける名前かどうかを指摘するのはルールなので、型は書かれたままの名前を持つ。
    person = Person.model_validate({"abbreviation": "Mishima,H.", "disclosed": disclosed})

    assert person.disclosed == disclosed
    assert Person.model_validate(person.model_dump()).disclosed == disclosed


@pytest.mark.parametrize("disclosed", ["email", {"email": True}, [1], [None], [["email"]], True])
def test_disclosed_not_given_as_a_list_of_names_is_rejected(disclosed: Any) -> None:
    with pytest.raises(ValidationError):
        Person.model_validate({"abbreviation": "Mishima,H.", "disclosed": disclosed})


def test_entry_submitters_given_as_one_person_are_rejected() -> None:
    with pytest.raises(ValidationError):
        Entry.model_validate({"alias": "contig_001", "submitters": {"abbreviation": "Tojo,M."}})


# === 型に無いキー (extra="allow") ===
#
# 利用側が固定している commit より新しいフィールドを持つ record も読め、読んだものを書き出しても失わない。
# 綴り違いや置き場違いのキーの指摘は ddbj-validator のルールが行う。


def test_unknown_keys_are_kept() -> None:
    project = Project.model_validate({"title": "x", "bogus": 1})
    assert project.title == "x"
    assert project.model_extra == {"bogus": 1}


def test_unknown_keys_survive_dump_and_validate() -> None:
    record = {
        "schema_version": "v3",
        "samples": [{"alias": "s1", "new_field": {"nested": [1, 2]}}],
        "new_top_level": "x",
    }
    dumped = DdbjRecord.model_validate(record).model_dump(exclude_none=True)
    assert dumped == record


def test_unknown_keys_do_not_relax_known_fields() -> None:
    with pytest.raises(ValidationError):
        Project.model_validate({"title": ["not", "a", "string"], "bogus": 1})


def test_unknown_keys_are_not_mistaken_for_known_fields() -> None:
    # 綴り違いのキーは、知っているフィールドには入らない。指摘はルールの仕事。
    sample = Sample.model_validate({"alias": "s1", "titel": "typo"})
    assert sample.title is None
    assert sample.model_extra == {"titel": "typo"}


# === schema_version ===
#
# 型に無いキーを受け取るので、別の major の record も形の上では読めてしまう。schema_version の値で止める。


def test_schema_version_v3_is_accepted() -> None:
    assert DdbjRecord.model_validate({"schema_version": "v3"}).schema_version == "v3"


def test_schema_version_may_be_omitted() -> None:
    assert DdbjRecord.model_validate({}).schema_version is None


@pytest.mark.parametrize("value", ["v2.3", "v2", "v1.0", "0.2", "3", "V3", "v3.0", ""])
def test_schema_version_of_another_major_is_rejected(value: str) -> None:
    with pytest.raises(ValidationError):
        DdbjRecord.model_validate({"schema_version": value})


def test_v2_record_is_not_read_as_v3(v2_valid_minimal: dict[str, Any]) -> None:
    # v2 の record は型の違い (common_source.organism が文字列) でも落ちるが、中身が v3 と同じ形の record でも
    # schema_version で止まることを確かめる。
    with pytest.raises(ValidationError) as excinfo:
        DdbjRecord.model_validate(v2_valid_minimal)
    assert ("schema_version",) in [error["loc"] for error in excinfo.value.errors()]


def test_bioproject_other_fixture_is_fully_populated(v3_bioproject_other: dict[str, Any]) -> None:
    # BP の "other" 系ルールが要求する説明が一通り載っている fixture であること。
    record = DdbjRecord.model_validate(v3_bioproject_other)
    assert record.projects is not None
    project = record.projects[0]
    target = project.target
    assert target is not None
    assert target.description
    assert target.method_description
    assert target.data_type_descriptions
    assert project.locus_tag_prefix is not None
    assert project.locus_tag_prefix[0].biosample_id
