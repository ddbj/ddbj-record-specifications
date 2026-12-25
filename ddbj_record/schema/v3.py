from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

# 全てのモデルは、型に無いキーも受け取り、書き出すときもそのまま保つ (extra="allow")。利用側はそれぞれ別の commit に
# 固定しているので、新しいフィールドを足した record を古い commit の型で読んでも失敗せず、往復で失わない。
# 綴り違いや置き場違いのキーの指摘は、ddbj-validator のルールが行う。

# 元の SDRF の行の番号 (0 始まり、見出しの次の行が 0)。
SdrfRowNumber = Annotated[int, Field(ge=0)]

# === Common types ===


class Organism(BaseModel):
    """生物種。最小限の項目だけを持ち、strain や isolate などは attributes に置く。"""

    name: str | None = Field(None, examples=["Homo sapiens"])
    common_name: str | None = Field(None, examples=["human"])
    # 元の形式では文字列で、前ゼロ・空・"not applicable" も書かれる。書かれたままの文字列を持ち、
    # taxonomy の番号として正しいかはルールで確かめる。
    taxonomy_id: str | None = Field(None, examples=["9606"])

    model_config = ConfigDict(extra="allow")


class Address(BaseModel):
    country: str | None = Field(None, examples=["Japan"])
    state: str | None = Field(None, examples=["Shizuoka"])
    city: str | None = Field(None, examples=["Mishima"])
    street: str | None = Field(None, examples=["Yata 1111"])
    postal_code: str | None = Field(None, examples=["411-8540"])

    model_config = ConfigDict(extra="allow")


class Organization(BaseModel):
    name: str | None = Field(None, examples=["National Institute of Genetics"])
    abbreviation: str | None = Field(None, examples=["NIG"])
    url: str | None = Field(None, examples=["http://www.ddbj.nig.ac.jp"])
    role: str | None = Field(None, examples=["owner"])
    type: str | None = Field(None, examples=["institution"])
    department: str | None = Field(None, examples=["DNA Data Bank of Japan"])
    address: Address | None = None
    ror_id: str | None = Field(None, examples=["https://ror.org/01xq5f0"])

    model_config = ConfigDict(extra="allow")


class Person(BaseModel):
    """人。role はこの場所での役割で、同じ人が複数の役割を持つときは Person を役割の数だけ書く。"""

    name: str | None = Field(None, examples=["Hanako Mishima"])
    first_name: str | None = Field(None, examples=["Hanako"])
    last_name: str | None = Field(None, examples=["Mishima"])
    abbreviation: str | None = Field(None, examples=["Mishima,H."])
    email: str | None = Field(None, examples=["mishima@ddbj.nig.ac.jp"])
    phone: str | None = None
    # 内線。phone があるときだけ意味を持つ。
    phone_extension: str | None = None
    fax: str | None = None
    # Trad の flat file に印字してよい連絡先の名前。書ける名前は "email" / "phone" / "fax" の 3 つで、
    # ほかの名前が無いかはルールで確かめる。
    # Trad の登録者の email / phone / fax は DDBJ がその人に連絡するためのもので、書いただけでは印字しない。
    # ここに挙げたものだけを、role が "contact" の登録者について、REFERENCE の 1 つ目 (Direct Submission) の
    # 住所の下に E-mail / Phone / Fax の行として印字する。挙げていても値の無いものは印字しない。None と [] は
    # どちらも「何も印字しない」。
    # 決めるのは Trad の flat file への印字だけ。論文の著者や JGA の DAC の連絡先のような、ほかの場所の Person の
    # 連絡先を公開するかどうかは、その形式の決まりに従う。
    disclosed: list[str] | None = Field(None, examples=[["email"]])
    orcid: str | None = Field(None, examples=["0000-0000-0000-0000"])
    role: str | None = Field(None, examples=["submitter"])
    organizations: list[Organization] | None = None

    model_config = ConfigDict(extra="allow")


class Attribute(BaseModel):
    # 名前は必須で、空白だけも不可。名前の無い属性は何の値かが分からず検証しようが
    # ない。正規化で前後の空白を落とすので、`"  "` も名前が無いのと同じになる。
    name: str = Field(pattern=r"\S", examples=["collection_date"])
    value: str | None = None
    unit: str | None = None

    model_config = ConfigDict(extra="allow")


class Identifier(BaseModel):
    """accession 以外の識別子 (SRA の IDENTIFIERS、Trad の secondary accession)。

    type は "primary" / "secondary" / "external" / "submitter" / "uuid"。
    namespace は external / submitter が持つ(例: "BioSample", "NGDC")。
    """

    type: str | None = Field(None, examples=["secondary"])
    value: str | None = Field(None, examples=["SRS000001"])
    label: str | None = None
    namespace: str | None = Field(None, examples=["BioSample"])

    model_config = ConfigDict(extra="allow")


class ExternalRef(BaseModel):
    """record の中に埋め込まれた、URL か DB の項目への参照。

    record のオブジェクトの間の関係は relations に置く。これはその関係の一部では
    なく、ある値そのものが外部の何かを指しているときに使う(参照アセンブリの名前、
    targeted locus のプローブなど)。
    """

    url: str | None = None
    db: str | None = Field(None, examples=["GenBank"])
    id: str | None = Field(None, examples=["NC_000001.11"])
    label: str | None = None

    model_config = ConfigDict(extra="allow")


# === Provenance ===


class GffMeta(BaseModel):
    """GFF の record 全体の情報。feature ごとの値 (source 列、score 列など) は Feature に置く。"""

    version: str | None = Field(None, examples=["3"])
    pragmas: list[str] | None = None
    source_tool: str | None = Field(None, examples=["DFAST"])

    model_config = ConfigDict(extra="allow")


class Provenance(BaseModel):
    """record の来歴。変換元の形式と分類、GFF の record 全体の情報。

    変換元ごとに持つ情報が違う。分かっている情報は型付きのフィールドに置き、それ以外は書かれたキーのまま持つ。
    """

    source_format: str | None = Field(None, examples=["GFF"])
    # WGS / GNM / MAG など。record は「何の record か」を示すフィールドを持たないので、変換元の分類はここに置く。
    submission_category: str | None = Field(None, examples=["WGS"])
    gff: GffMeta | None = None

    model_config = ConfigDict(extra="allow")


# === ST.26 ===


class InventionTitle(BaseModel):
    title: str | None = None
    language_code: str | None = Field(None, examples=["ja"])

    model_config = ConfigDict(extra="allow")


class ApplicationIdentification(BaseModel):
    ip_office_code: str | None = Field(None, examples=["JP"])
    application_number_text: str | None = None
    filing_date: str | None = Field(None, examples=["2024-01-15"])

    model_config = ConfigDict(extra="allow")


class St26Submission(BaseModel):
    """ST.26 (WIPO) の特許配列リストの出願情報。来歴ではなく、登録の内容そのもの。

    配列 (SequenceData) より前の全てと、JPO が末尾に足す Bibliography、欠番にした配列の番号を持つ。
    配列そのものは sequences.entries[] (配列ごとの ST.26 の値は entries[].st26)。
    """

    dtd_version: str | None = Field(None, examples=["V1_3"])
    # ルート要素の fileName。出願人が付けた名前で、JPO から届くファイルの名前 (公報番号) とは別。
    file_name: str | None = None
    software_name: str | None = None
    software_version: str | None = None
    production_date: str | None = None
    original_language: str | None = Field(None, examples=["ja"])
    non_english_language: str | None = Field(None, examples=["ja"])
    applicant_file_reference: str | None = None
    application: ApplicationIdentification | None = None
    earliest_priority: ApplicationIdentification | None = None
    # ST.26 が書く出願人と発明者は、筆頭の 1 人ずつ。language_code は ApplicantName / InventorName の属性。
    applicant_name: str | None = None
    applicant_name_language_code: str | None = Field(None, examples=["ja"])
    # applicant_name / inventor_name のラテン文字の翻字。
    applicant_name_latin: str | None = None
    inventor_name: str | None = None
    inventor_name_language_code: str | None = Field(None, examples=["ja"])
    inventor_name_latin: str | None = None
    # 言語ごとの発明の名称。同じ言語のものが 2 つあることもあるので、書かれた順に持つ。
    invention_titles: list[InventionTitle] | None = None
    # SequenceData の数 ("000" の欠番も数える)。entry の数とは合わないことがあり (手で直されたファイルには、
    # 4 と書いて 8 つ持つものがある)、配列から数え直せるとは限らない。int にするのは、DTD は #PCDATA だが
    # ST.26 が配列の数と定めていて、保存されている値がどれも整数として読めるから。
    sequence_total_quantity: int | None = None
    # 配列が "000" の SequenceData の番号。"000" は、その番号の配列を欠番にしたことを表すので、entry に
    # しない。entry の alias (配列番号) と同じく書かれたままの文字列で持つ。ST.26 は配列番号を 1 から
    # 始まる連続した整数とするので、entry と欠番の番号から SequenceData の並びが戻る (崩れたものは検証で止める)。
    skipped_sequence_id_numbers: list[str] | None = None
    # 以下は JPO が公報の書誌から足したもの (Bibliography。WIPO の DTD には無い)。
    # 公報の日付。DDBJ が公開した日 (record に入れない、登録システムの日付) とは別。
    published_date: str | None = Field(None, examples=["2024-12-03"])
    # 公報の書誌の優先権。earliest_priority (配列表に書かれた優先権) と庁・番号・日付が一致しないものや、
    # 別の出願を指すものもあるので、1 つにまとめない。
    bibliography_priority: ApplicationIdentification | None = None

    model_config = ConfigDict(extra="allow")


# === Submission ===


class SraContact(BaseModel):
    """SRA SUBMISSION/CONTACTS/CONTACT。登録の経過を知らせる宛先。"""

    name: str | None = None
    inform_on_status: str | None = Field(None, examples=["mishima@ddbj.nig.ac.jp"])
    inform_on_error: str | None = Field(None, examples=["mishima@ddbj.nig.ac.jp"])

    model_config = ConfigDict(extra="allow")


class SraActionLegacy(BaseModel):
    """SRA XSD 1.5 より前の ACTION にだけある属性。"""

    hold_for_period: str | None = None
    notes: str | None = None

    model_config = ConfigDict(extra="allow")


class SraAction(BaseModel):
    """SRA SUBMISSION/ACTIONS/ACTION の 1 つ。書かれた順に並べる。

    type は ACTION の子要素の名前("ADD" / "MODIFY" / "VALIDATE" / "HOLD" /
    "RELEASE" / "SUPPRESS" / "PROTECT")。object_type は @schema の値そのまま。
    """

    type: str | None = Field(None, examples=["ADD"])
    source: str | None = Field(None, examples=["DRA000001.experiment.xml"])
    object_type: str | None = Field(None, examples=["experiment"])
    target: str | None = None
    hold_until_date: str | None = Field(None, examples=["2025-01-01"])
    legacy: SraActionLegacy | None = None

    model_config = ConfigDict(extra="allow")


class SraSubmissionLegacy(BaseModel):
    """SRA XSD 1.5 より前の SUBMISSION にだけある要素と属性。"""

    submission_id: str | None = None
    files: list[File] | None = None

    model_config = ConfigDict(extra="allow")


class SraSubmission(BaseModel):
    """SRA の SUBMISSION が持つ、登録の手続きについての情報。"""

    lab_name: str | None = None
    submission_date: str | None = None
    submission_comment: str | None = None
    contacts: list[SraContact] | None = None
    actions: list[SraAction] | None = None
    legacy: SraSubmissionLegacy | None = None

    model_config = ConfigDict(extra="allow")


class CibexExperiment(BaseModel):
    title: str | None = None
    design_type: str | None = None
    factor: str | None = None
    common_reference: str | None = None
    quality_control_description: str | None = None
    number_of_hybridizations: int | None = None
    description: str | None = None

    model_config = ConfigDict(extra="allow")


class CibexSubmitter(BaseModel):
    """Person に写さない: 住所、所属、研究室が 1 つずつの自由記述で、Organization の形に分けられない。"""

    first_name: str | None = None
    middle_initials: str | None = None
    last_name: str | None = None
    organization: str | None = None
    department: str | None = None
    laboratory: str | None = None
    address: str | None = None

    model_config = ConfigDict(extra="allow")


class CibexReference(BaseModel):
    """Publication に写さない: 著者は 1 つの文字列、頁は「13784-9」のような 1 つの値、年は日付でない。"""

    title: str | None = None
    author: str | None = None
    journal: str | None = None
    year: str | None = None
    volume: str | None = None
    issue: str | None = None
    page: str | None = None
    pubmed_id: str | None = None

    model_config = ConfigDict(extra="allow")


class CibexDataField(BaseModel):
    """データファイルの列の 1 つと、その説明 (CIBEX の * data text field)。"""

    field: str | None = Field(None, examples=["F532 Median"])
    description: str | None = None

    model_config = ConfigDict(extra="allow")


class CibexArrayDesign(BaseModel):
    accession: str | None = Field(None, examples=["CAR273"])
    model_name: str | None = None
    technology_type: str | None = None
    surface_type: str | None = None
    number_of_features: int | None = None
    reporter_type: str | None = None
    strand_type: str | None = None
    substrate_type: str | None = None
    attachment: str | None = None
    design_provider: str | None = None
    array_design_protocol: str | None = None
    description: str | None = None
    file: str | None = None
    data_fields: list[CibexDataField] | None = None

    model_config = ConfigDict(extra="allow")


class CibexSample(BaseModel):
    name: str | None = None
    organism: str | None = None
    organism_part: str | None = None
    sex: str | None = None
    age: str | None = None
    strain_or_line: str | None = None
    cell_line: str | None = None
    cell_type: str | None = None
    developmental_stage: str | None = None
    disease_state: str | None = None
    genetic_modification: str | None = None
    individual: str | None = None
    individual_genetic_characteristics: str | None = None
    growth_condition_protocol: str | None = None
    treatment_protocol: str | None = None
    biosource_provider: str | None = None
    description: str | None = None

    model_config = ConfigDict(extra="allow")


class CibexLabeledExtract(BaseModel):
    label: str | None = None
    label_compound: str | None = None
    extraction_protocol: str | None = None
    labeling_protocol: str | None = None
    pooling_protocol: str | None = None

    model_config = ConfigDict(extra="allow")


class CibexHybridization(BaseModel):
    name: str | None = None
    array_design_accession: str | None = None
    hybridization_protocol: str | None = None
    scanning_protocol: str | None = None
    description: str | None = None
    file: str | None = None
    data_fields: list[CibexDataField] | None = None

    model_config = ConfigDict(extra="allow")


class CibexSummary(BaseModel):
    name: str | None = None
    normalization_protocol: str | None = None
    transformation_protocol: str | None = None
    description: str | None = None
    file: str | None = None
    data_fields: list[CibexDataField] | None = None

    model_config = ConfigDict(extra="allow")


class Cibex(BaseModel):
    """GEA に移す前の CIBEX の登録 (CBX)。GEA の experiment 1 つに 1 つ対応する。"""

    accession: str | None = Field(None, examples=["CBX100"])
    release_date: str | None = None
    experiment: CibexExperiment | None = None
    submitters: list[CibexSubmitter] | None = None
    references: list[CibexReference] | None = None
    protocols: list[Protocol] | None = None
    array_designs: list[CibexArrayDesign] | None = None
    samples: list[CibexSample] | None = None
    labeled_extracts: list[CibexLabeledExtract] | None = None
    hybridizations: list[CibexHybridization] | None = None
    summaries: list[CibexSummary] | None = None

    model_config = ConfigDict(extra="allow")


class GeaSubmissionLegacy(BaseModel):
    """移した GEA の experiment にだけあるもの。CIBEX から移したものの IDF の Comment[CIBEX *] と
    CIBEX の元の登録、表として読めない過去の版の SDRF。
    """

    cibex_accept_date: str | None = None
    cibex_public_release_date: str | None = None
    cibex_submitter: str | None = None
    cibex: Cibex | None = None
    # SDRF として保存されていたが、Source Name で始まるタブ区切りの表ではないもの (CSV や、
    # SDRF の代わりに保存された IDF)。ファイルのまま指す (文字列にすると、登録システムが空白を
    # まとめたときにタブ区切りの欄が壊れる)。filename は IDF の SDRF File の値、checksum は保存された
    # バイト列のもの。その版の record は SDRF から作るオブジェクトを持たない。
    unread_sdrf: File | None = None

    model_config = ConfigDict(extra="allow")


class GeaSubmission(BaseModel):
    """GEA の IDF の、MAGE-TAB の版と SDRF のファイル名、GEA が Comment[...] に書く項目。"""

    magetab_version: str | None = Field(None, examples=["1.1"])
    sdrf_file: str | None = Field(None, examples=["E-GEAD-1005.sdrf.txt"])
    experiment_type: str | None = Field(None, examples=["transcription profiling by array"])
    channel_type: str | None = Field(None, examples=["single-channel"])
    # SDRF の Array Design REF をまとめたもの。
    array_design_ref: str | None = Field(None, examples=["A-GEAD-210"])
    last_update_date: str | None = None
    # ヒトのデータの公開を、NBDC / DBCLS のデータアクセス委員会が承認したことを述べる文。
    nbdc_approval: str | None = None
    dbcls_approval: str | None = None
    # IDF の Comment[AdditionalFile:x] が挙げる、SDRF の外のファイル。filetype は x。
    additional_files: list[File] | None = None
    legacy: GeaSubmissionLegacy | None = None

    model_config = ConfigDict(extra="allow")


class Submission(BaseModel):
    accession: str | None = Field(None, examples=["DRA000001"])
    alias: str | None = None
    title: str | None = None
    # 連絡先は role が "contact" の人。
    submitters: list[Person] | None = None
    hold_date: str | None = Field(None, examples=["2025-01-01"])
    comments: list[str] | None = None
    st26: St26Submission | None = None
    sra: SraSubmission | None = None
    gea: GeaSubmission | None = None
    attributes: list[Attribute] | None = None
    identifiers: list[Identifier] | None = None
    center_name: str | None = Field(None, examples=["NIG"])
    broker_name: str | None = None

    model_config = ConfigDict(extra="allow")


# === Project ===


class Publication(BaseModel):
    title: str | None = None
    # 出版物の種類 ("journal" / "thesis" / "proceedings" / "book" / "patent")。flat file の JOURNAL 行の書き方が
    # 種類で違うので持つ。省いたときは、種類が書かれていないことだけを表す (journal とはみなさない)。
    type: str | None = Field(None, examples=["journal"])
    pubmed_id: str | None = Field(None, examples=["12345678"])
    doi: str | None = Field(None, examples=["10.1038/nature12345"])
    status: str | None = Field(None, examples=["published"])
    date: str | None = Field(None, examples=["2025-01-01"])
    journal: str | None = Field(None, examples=["Nature"])
    volume: str | None = None
    issue: str | None = None
    pages_from: str | None = None
    pages_to: str | None = None
    # 論文の所在の URL。DOI も PubMed ID も無い論文 (preprint、投稿中のもの) を指すために持つ。
    url: str | None = Field(None, examples=["https://www.biorxiv.org/content/10.1101/2023.01.01.000001v1"])
    authors: list[Person] | None = None
    consortiums: list[str] | None = None
    # 論文が配列のどの範囲についてのものか。flat file の REFERENCE 行の括弧の中 ("bases 1 to 660"、
    # "bases 1 to 300; 500 to 660"、"sites" など) を書かれたまま持つ。範囲を言わない論文では省く。
    # 塩基の範囲は entry ごとのものなので、sequences.entries[].publications の論文に書く。sequences.publications の
    # 論文には、全ての entry に当てはまるもの ("sites") だけを書く。project の論文には書かない。
    location: str | None = Field(None, examples=["bases 1 to 660"])

    model_config = ConfigDict(extra="allow")


class Grant(BaseModel):
    title: str | None = None
    agency: str | None = None
    id: str | None = None

    model_config = ConfigDict(extra="allow")


class ProjectTarget(BaseModel):
    sample_scope: str | None = Field(None, examples=["monoisolate"])
    material: str | None = Field(None, examples=["genome"])
    capture: str | None = Field(None, examples=["whole"])
    method: str | None = Field(None, examples=["sequencing"])
    data_types: list[str] | None = None
    # BP は sample_scope / material / capture が "other" のとき Target/Description に、
    # method が "other" のとき Method 本文に説明を要求する（BP_R0009-R0013, BP_R0019）。
    # 説明を持てないと「説明が無い」と誤検知するので、選択肢と対で保持する。
    description: str | None = None
    method_description: str | None = None
    # data_type ごとの説明。data_types と対にするため relevance と同じ dict[str, str]。
    data_type_descriptions: dict[str, str] | None = None

    model_config = ConfigDict(extra="allow")


class LocusTagPrefix(BaseModel):
    """locus_tag prefix と、それを申告した BioSample の対。

    BP は prefix 単独では検証できない（BP_R0021 が prefix と BioSample の組を
    BioSample DB と突き合わせ、BP_R0022 が biosample_id の形式を見る）。
    Trad のように対になる BioSample が無い場合は biosample_id を省く。
    """

    prefix: str | None = Field(None, examples=["ECK12"])
    biosample_id: str | None = Field(None, examples=["SAMD00123456"])

    model_config = ConfigDict(extra="allow")


class ProjectLegacy(BaseModel):
    """SRA XSD 1.5 より前の STUDY にだけある要素。"""

    # DESCRIPTOR/PROJECT_ID(NCBI Genome Project の番号)
    project_id: str | None = None

    model_config = ConfigDict(extra="allow")


class ExperimentalFactor(BaseModel):
    """MAGE-TAB の IDF の Experimental Factor Name / Type の 1 組。

    値は experiments[].pool.members[].factor_values に置く。
    """

    name: str | None = Field(None, examples=["treatment"])
    type: str | None = Field(None, examples=["compound"])

    model_config = ConfigDict(extra="allow")


class Protocol(BaseModel):
    """MAGE-TAB の IDF の Protocol Name / Type / Description の 1 組 (CIBEX の Protocol も)。

    name は、各オブジェクトの protocol_refs から指される。
    """

    name: str | None = Field(None, examples=["P-GEAD-16"])
    type: str | None = Field(None, examples=["nucleic acid extraction protocol"])
    description: str | None = None

    model_config = ConfigDict(extra="allow")


class Project(BaseModel):
    accession: str | None = Field(None, examples=["PRJDB12345"])
    alias: str | None = None
    # BioProject の ProjectDescr/Name。title とは別の短い名前。
    name: str | None = None
    title: str | None = None
    description: str | None = None
    # BioProject の構造の種類 ("primary" / "umbrella")。研究の種類は study_types に置く。
    project_type: str | None = Field(None, examples=["primary"])
    # project_type が "umbrella" のときの種類。
    umbrella_subtype: str | None = Field(None, examples=["eComparativeGenomics"])
    # umbrella_subtype が "other" のときの説明（BP_R0008）。
    umbrella_subtype_description: str | None = None
    # SRA / JGA の研究の種類 ("WGS"、"Case-Control" など) と、MAGE-TAB の Experimental Design。
    study_types: list[str] | None = None
    experimental_factors: list[ExperimentalFactor] | None = None
    protocols: list[Protocol] | None = None
    organism: Organism | None = None
    publications: list[Publication] | None = None
    grants: list[Grant] | None = None
    keywords: list[str] | None = None
    # BioProject の Relevance。選んだ分野と、その説明 (BP は分野ごとに文字列を書ける)。
    relevance: dict[str, str] | None = None
    locus_tag_prefix: list[LocusTagPrefix] | None = None
    # BioProject の ProjectTypeSubmission の Target と Method。
    target: ProjectTarget | None = None
    attributes: list[Attribute] | None = None
    identifiers: list[Identifier] | None = None
    center_name: str | None = None
    broker_name: str | None = None
    # SRA STUDY の DESCRIPTOR。description は STUDY_ABSTRACT を持つ。
    study_description: str | None = None
    center_project_name: str | None = None
    # SRA XSD 1.5d2 の DESCRIPTOR/CENTER_NAME。STUDY@center_name とは別の要素。
    descriptor_center_name: str | None = None
    # STUDY_TYPE@new_study_type。XSD は existing_study_type が "Other" のときに使うと説明する。
    new_study_type: str | None = None
    legacy: ProjectLegacy | None = None

    model_config = ConfigDict(extra="allow")


# === Sample ===


class Sample(BaseModel):
    accession: str | None = Field(None, examples=["SAMD00123456"])
    alias: str | None = None
    title: str | None = None
    # SRA の DESCRIPTION、BioSample の Comment/Paragraph。
    description: str | None = None
    organism: Organism | None = None
    attributes: list[Attribute] | None = None
    # BioSample の package。
    package: str | None = Field(None, examples=["MIGS.ba"])
    # JGA の sample の提供者と、群 ("case" / "control" など)。
    donor_id: str | None = None
    sample_group_type: str | None = Field(None, examples=["case"])
    identifiers: list[Identifier] | None = None
    center_name: str | None = None
    broker_name: str | None = None
    # SRA SAMPLE_NAME。個人を特定しない名前と、個体の名前。
    anonymized_name: str | None = None
    individual_name: str | None = None
    # MAGE-TAB の Source の Comment[x] の列 (name が x)。Submission.comments のような自由記述ではない。
    comments: list[Attribute] | None = None
    # この Source が現れる SDRF の行の番号 (PoolMember.sdrf_rows と同じ)。
    sdrf_rows: list[SdrfRowNumber] | None = None

    model_config = ConfigDict(extra="allow")


# === Experiment ===


class LibraryLegacy(BaseModel):
    """SRA XSD 1.5 より前の LIBRARY_DESCRIPTOR にだけある属性。"""

    # LIBRARY_LAYOUT/PAIRED@ORIENTATION
    orientation: str | None = Field(None, examples=["5'-3'-3'-5'"])

    model_config = ConfigDict(extra="allow")


class LibraryDescriptor(BaseModel):
    name: str | None = None
    strategy: str | None = Field(None, examples=["WGS"])
    source: str | None = Field(None, examples=["GENOMIC"])
    selection: str | None = Field(None, examples=["RANDOM"])
    # "single" / "paired"。
    layout: str | None = Field(None, examples=["paired"])
    # paired の insert size とその標準偏差。
    nominal_length: int | None = None
    nominal_sdev: float | None = None
    construction_protocol: str | None = None
    pooling_strategy: str | None = None
    legacy: LibraryLegacy | None = None

    model_config = ConfigDict(extra="allow")


class TargetedLocus(BaseModel):
    name: str | None = Field(None, examples=["16S rRNA"])
    description: str | None = None
    probe_set: ExternalRef | None = None

    model_config = ConfigDict(extra="allow")


class ColorMatrixEntry(BaseModel):
    """SOLiD の 2 塩基と色の対応(ABI_SOLID/COLOR_MATRIX/COLOR)。"""

    dibase: str | None = Field(None, examples=["AC"])
    color: str | None = Field(None, examples=["1"])

    model_config = ConfigDict(extra="allow")


class PlatformLegacy(BaseModel):
    """SRA XSD 1.5 より前の PLATFORM にだけある、装置ごとの運転条件。"""

    cycle_count: int | None = None
    sequence_length: int | None = None
    cycle_sequence: str | None = None
    flow_count: int | None = None
    flow_sequence: str | None = None
    key_sequence: str | None = None
    color_matrix: list[ColorMatrixEntry] | None = None
    color_matrix_code: str | None = None

    model_config = ConfigDict(extra="allow")


class Platform(BaseModel):
    type: str | None = Field(None, examples=["ILLUMINA"])
    instrument_model: str | None = Field(None, examples=["Illumina HiSeq 2500"])
    # JGA の array の名前・説明・提供元。
    array_name: str | None = None
    array_description: str | None = None
    array_provider: str | None = None
    # MAGE-TAB の Array Design REF。db は "array_design"。
    array_design: RelationTarget | None = None
    legacy: PlatformLegacy | None = None

    model_config = ConfigDict(extra="allow")


class RelativeOrder(BaseModel):
    follows_read_index: int | None = None
    precedes_read_index: int | None = None

    model_config = ConfigDict(extra="allow")


class Basecall(BaseModel):
    """EXPECTED_BASECALL_TABLE の 1 行。バーコードなど、その位置に来るはずの配列。"""

    value: str | None = Field(None, examples=["ACGTACGT"])
    read_group_tag: str | None = None
    min_match: int | None = None
    max_mismatch: int | None = None
    match_edge: str | None = Field(None, examples=["start"])

    model_config = ConfigDict(extra="allow")


class BasecallTable(BaseModel):
    base_coord: int | None = None
    default_length: int | None = None
    basecalls: list[Basecall] | None = None

    model_config = ConfigDict(extra="allow")


class ExpectedBasecall(BaseModel):
    """READ_SPEC/EXPECTED_BASECALL。表でなく 1 つの配列を書く。"""

    value: str | None = Field(None, examples=["TCAG"])
    base_coord: int | None = None
    default_length: int | None = None

    model_config = ConfigDict(extra="allow")


class ReadSpecLegacy(BaseModel):
    """SRA XSD 1.5 より前の、READ_SPEC の位置の決め方。"""

    cycle_coord: int | None = None
    expected_basecall: ExpectedBasecall | None = None

    model_config = ConfigDict(extra="allow")


class ReadSpec(BaseModel):
    read_index: int | None = None
    read_label: str | None = None
    read_class: str | None = Field(None, examples=["Application Read"])
    read_type: str | None = Field(None, examples=["Forward"])
    # 読みの位置は次の 3 つ(1.5 より前は legacy の 2 つを加えた 5 つ)のどれか 1 つで決める。
    base_coord: int | None = None
    relative_order: RelativeOrder | None = None
    expected_basecall_table: BasecallTable | None = None
    legacy: ReadSpecLegacy | None = None

    model_config = ConfigDict(extra="allow")


class SpotDescriptorLegacy(BaseModel):
    """SRA XSD 1.5 より前の SPOT_DECODE_SPEC にだけある要素。"""

    number_of_reads_per_spot: int | None = None
    adapter_spec: str | None = None

    model_config = ConfigDict(extra="allow")


class SpotDescriptor(BaseModel):
    spot_length: int | None = None
    reads: list[ReadSpec] | None = None
    legacy: SpotDescriptorLegacy | None = None

    model_config = ConfigDict(extra="allow")


class PipelineStep(BaseModel):
    step_index: str | None = None
    # 前の step の step_index。最初の step は "NIL"。
    prev_step_indexes: list[str] | None = None
    program: str | None = None
    version: str | None = None
    section_name: str | None = None
    notes: str | None = None

    model_config = ConfigDict(extra="allow")


class Gap(BaseModel):
    """DESIGN/GAP_DESCRIPTOR/GAP。

    type は GAP_TYPE の子要素の名前("MatePair" / "PairedEnd" / "Tandem")。
    """

    type: str | None = Field(None, examples=["PairedEnd"])
    orientation: str | None = None
    link5: str | None = Field(None, examples=["R3"])
    link3: str | None = Field(None, examples=["F3"])
    min_length: int | None = None
    max_length: int | None = None
    mean: float | None = None
    stdev: float | None = None

    model_config = ConfigDict(extra="allow")


class BaseCalling(BaseModel):
    """PROCESSING/BASE_CALLS。"""

    base_caller: str | None = None
    sequence_space: str | None = Field(None, examples=["Base Space"])

    model_config = ConfigDict(extra="allow")


class QualityScoring(BaseModel):
    """PROCESSING/QUALITY_SCORES。"""

    qtype: str | None = Field(None, examples=["phred"])
    quality_scorer: str | None = None
    number_of_levels: int | None = None
    multiplier: float | None = None

    model_config = ConfigDict(extra="allow")


class ExperimentLegacy(BaseModel):
    """SRA XSD 1.5 より前の EXPERIMENT にだけある要素と属性。"""

    expected_number_runs: int | None = None
    gaps: list[Gap] | None = None
    base_calling: BaseCalling | None = None
    quality_scoring: list[QualityScoring] | None = None

    model_config = ConfigDict(extra="allow")


class ReadLabel(BaseModel):
    value: str | None = None
    read_group_tag: str | None = None

    model_config = ConfigDict(extra="allow")


class Extract(BaseModel):
    """MAGE-TAB の Extract。Source から取り出した材料。

    comments は Comment[x] の列 (name が x)。
    """

    name: str | None = None
    material_type: str | None = Field(None, examples=["total RNA"])
    # この材料を作るのに使った protocol。MAGE-TAB でこのノードの前に並ぶ Protocol REF。
    protocol_refs: list[str] | None = None
    comments: list[Attribute] | None = None

    model_config = ConfigDict(extra="allow")


class FactorValue(BaseModel):
    """MAGE-TAB の Factor Value[name] の列と、その後の Unit[unit_type] の列。"""

    name: str | None = Field(None, examples=["time"])
    value: str | None = Field(None, examples=["24"])
    unit: str | None = Field(None, examples=["hour"])
    unit_type: str | None = Field(None, examples=["time unit"])

    model_config = ConfigDict(extra="allow")


class PoolMember(BaseModel):
    """1 つの experiment に混ぜた sample の 1 つ(SRA SAMPLE_DESCRIPTOR/POOL)。

    MAGE-TAB では、Assay に入る Labeled Extract (無ければ Extract) の 1 つ。member_name が
    Labeled Extract Name、sample が元の Source、extract が途中の Extract。
    member_name は run / analysis の data_blocks[].member_name から指される。
    """

    sample: RelationTarget | None = None
    member_name: str | None = None
    proportion: float | None = None
    read_labels: list[ReadLabel] | None = None
    # MAGE-TAB の Labeled Extract の Label と、その前に並ぶ Protocol REF。
    label: str | None = Field(None, examples=["Cy3"])
    protocol_refs: list[str] | None = None
    extract: Extract | None = None
    # dual-channel では channel ごとに値が違うので、Assay でなく member に置く。
    factor_values: list[FactorValue] | None = None
    # SDRF のデータファイルの後に書かれた、MAGE-TAB がそこに置かない列 (Characteristics、
    # Parameter Value、Replicate)。Factor Value と同じく行の値なので member に置く。name は列の
    # 見出し、value はその行の値で、見出しの並びのまま。Unit[y] の列も見出しごと 1 つの要素にし、
    # unit は使わない (前の列の unit にすると y を失う)。移した過去の版にだけある。
    misplaced_columns: list[Attribute] | None = None
    # この member が現れる SDRF の行の番号。行は、その番号を持つ sample、member、run / analysis から作り直す
    # (tests/fixtures/v3/mapping/gea.yml の冒頭)。
    sdrf_rows: list[SdrfRowNumber] | None = None

    model_config = ConfigDict(extra="allow")


class Pool(BaseModel):
    default_member: PoolMember | None = None
    members: list[PoolMember] | None = None

    model_config = ConfigDict(extra="allow")


class Experiment(BaseModel):
    accession: str | None = Field(None, examples=["DRX000001"])
    alias: str | None = None
    title: str | None = None
    # SRA の DESIGN_DESCRIPTION。
    description: str | None = None
    library: LibraryDescriptor | None = None
    platform: Platform | None = None
    targeted_loci: list[TargetedLocus] | None = None
    spot_descriptor: SpotDescriptor | None = None
    processing: list[PipelineStep] | None = None
    attributes: list[Attribute] | None = None
    identifiers: list[Identifier] | None = None
    center_name: str | None = None
    broker_name: str | None = None
    pool: Pool | None = None
    sample_demux_directive: str | None = Field(None, examples=["leave_as_pool"])
    # MAGE-TAB の Assay の Technology Type、前に並ぶ Protocol REF、Comment[x] の列。
    technology_type: str | None = Field(None, examples=["array assay"])
    protocol_refs: list[str] | None = None
    comments: list[Attribute] | None = None
    legacy: ExperimentLegacy | None = None

    model_config = ConfigDict(extra="allow")


# === Run ===


class FileLegacy(BaseModel):
    """SRA XSD 1.5 より前の FILE にだけある要素。"""

    data_series_labels: list[str] | None = None

    model_config = ConfigDict(extra="allow")


class File(BaseModel):
    filename: str | None = None
    # MAGE-TAB では、ファイルの列の名前 ("Array Data File" など)。
    filetype: str | None = Field(None, examples=["fastq"])
    checksum_method: str | None = Field(None, examples=["MD5"])
    checksum: str | None = None
    # JGA の、暗号化する前のファイルの checksum。
    unencrypted_checksum: str | None = None
    # fastq の品質値の読み方。SRA 形式への変換に要る。
    quality_scoring_system: str | None = Field(None, examples=["phred"])
    quality_encoding: str | None = Field(None, examples=["ascii"])
    ascii_offset: str | None = Field(None, examples=["!"])
    read_labels: list[str] | None = None
    legacy: FileLegacy | None = None

    model_config = ConfigDict(extra="allow")


class DataBlockLegacy(BaseModel):
    """SRA XSD 1.5 より前の DATA_BLOCK にだけある、装置上の位置と読みの数。"""

    sector: int | None = None
    region: int | None = None
    format_code: int | None = None
    number_channels: int | None = None
    total_spots: int | None = None
    total_reads: int | None = None

    model_config = ConfigDict(extra="allow")


class DataBlock(BaseModel):
    """files をまとめる単位(SRA / JGA の DATA_BLOCK)。

    member_name は experiment の pool.members[].member_name を指す。
    """

    name: str | None = None
    serial: int | None = None
    member_name: str | None = None
    files: list[File] | None = None
    legacy: DataBlockLegacy | None = None

    model_config = ConfigDict(extra="allow")


class RunLegacy(BaseModel):
    """SRA XSD 1.5 より前の RUN にだけある属性。

    instrument_model は RUN の属性で、PLATFORM の INSTRUMENT_MODEL とは別に書かれる。
    """

    instrument_model: str | None = None
    instrument_name: str | None = None
    run_file: str | None = None
    total_data_blocks: int | None = None

    model_config = ConfigDict(extra="allow")


class Run(BaseModel):
    accession: str | None = Field(None, examples=["DRR000001"])
    alias: str | None = None
    title: str | None = None
    run_date: str | None = None
    # JGA の data の種類 ("sequencing"、"array"、"metabolite"、"image")。
    data_type: str | None = Field(None, examples=["sequencing"])
    data_blocks: list[DataBlock] | None = None
    attributes: list[Attribute] | None = None
    identifiers: list[Identifier] | None = None
    center_name: str | None = None
    broker_name: str | None = None
    run_center: str | None = None
    # experiment の値をこの run に限って上書きするもの。
    platform: Platform | None = None
    spot_descriptor: SpotDescriptor | None = None
    processing: list[PipelineStep] | None = None
    sample_demux_directive: str | None = None
    # MAGE-TAB でこのファイルの前に並ぶ Protocol REF と、ファイルの Comment[x] の列。
    protocol_refs: list[str] | None = None
    comments: list[Attribute] | None = None
    # このファイルが現れる SDRF の行の番号 (PoolMember.sdrf_rows と同じ) と、SDRF のファイルの列の中での
    # 位置 (0 始まり。左端のファイルの列が 0)。
    sdrf_rows: list[SdrfRowNumber] | None = None
    sdrf_column: int | None = Field(None, ge=0)
    legacy: RunLegacy | None = None

    model_config = ConfigDict(extra="allow")


# === Analysis ===


class StandardAssembly(BaseModel):
    short_name: str | None = Field(None, examples=["GRCh38"])
    names: list[ExternalRef] | None = None

    model_config = ConfigDict(extra="allow")


class CustomAssembly(BaseModel):
    description: str | None = None
    sources: list[ExternalRef] | None = None

    model_config = ConfigDict(extra="allow")


class RunLabel(BaseModel):
    """アラインメントの read group と、それが来た run の対応。"""

    run: RelationTarget | None = None
    data_block_name: str | None = None
    read_group_label: str | None = None

    model_config = ConfigDict(extra="allow")


class SeqLabel(BaseModel):
    """アラインメントの参照配列の名前と、その配列の対応。"""

    accession: str | None = Field(None, examples=["NC_000001.11"])
    gi: str | None = None
    data_block_name: str | None = None
    seq_label: str | None = Field(None, examples=["chr1"])

    model_config = ConfigDict(extra="allow")


class ReferenceAlignment(BaseModel):
    """ANALYSIS_TYPE/REFERENCE_ALIGNMENT。

    run_labels と seq_labels はアラインメントの中の名前(read group と参照配列)を
    外の run や配列と結ぶ表で、analysis というオブジェクトについての関係ではない。
    """

    standard_assembly: StandardAssembly | None = None
    custom_assembly: CustomAssembly | None = None
    run_labels: list[RunLabel] | None = None
    seq_labels: list[SeqLabel] | None = None
    includes_unaligned_reads: bool | None = None
    marks_duplicate_reads: bool | None = None
    includes_failed_reads: bool | None = None

    model_config = ConfigDict(extra="allow")


class Analysis(BaseModel):
    accession: str | None = Field(None, examples=["DRZ000001"])
    alias: str | None = None
    title: str | None = None
    description: str | None = None
    # SRA と JGA の analysis の種類を、1 つの語彙で持つ。
    analysis_type: str | None = Field(None, examples=["de_novo_assembly"])
    analysis_date: str | None = None
    data_blocks: list[DataBlock] | None = None
    processing: list[PipelineStep] | None = None
    attributes: list[Attribute] | None = None
    identifiers: list[Identifier] | None = None
    center_name: str | None = None
    broker_name: str | None = None
    analysis_center: str | None = None
    reference_alignment: ReferenceAlignment | None = None
    # MAGE-TAB でこのファイルの前に並ぶ Protocol REF と、ファイルの Comment[x] の列。
    protocol_refs: list[str] | None = None
    comments: list[Attribute] | None = None
    # このファイルが現れる SDRF の行の番号 (PoolMember.sdrf_rows と同じ) と、SDRF のファイルの列の中での
    # 位置 (0 始まり。左端のファイルの列が 0)。
    sdrf_rows: list[SdrfRowNumber] | None = None
    sdrf_column: int | None = Field(None, ge=0)

    model_config = ConfigDict(extra="allow")


# === Array Design (GEA: A-GEAD) ===


class TermSource(BaseModel):
    name: str | None = None
    file: str | None = None
    version: str | None = None

    model_config = ConfigDict(extra="allow")


class ArrayDesignLegacy(BaseModel):
    cibex_public_release_date: str | None = None

    model_config = ConfigDict(extra="allow")


class ArrayDesign(BaseModel):
    """GEA のアレイ設計 (A-GEAD)。ADF の見出しと、表を含むファイルそのもの。

    ADF の表 (プローブ 1 つ 1 行) は装置メーカーごとの形式で、ファイルとして保管する。見出しの
    欄は file の見出しから読んだもので、正本は file。
    """

    accession: str | None = Field(None, examples=["A-GEAD-210"])
    alias: str | None = None
    name: str | None = None
    version: str | None = None
    provider: str | None = None
    printing_protocol: str | None = None
    technology_type: str | None = None
    surface_type: str | None = None
    substrate_type: str | None = None
    sequence_polymer_type: str | None = None
    term_sources: list[TermSource] | None = None
    organism: Organism | None = None
    description: str | None = None
    submitted_name: str | None = None
    file: File | None = None
    legacy: ArrayDesignLegacy | None = None

    model_config = ConfigDict(extra="allow")


# === Sequences & Entries ===


class Qualifier(BaseModel):
    """INSDC の qualifier の値。alias は record の中での識別子。

    値の無い qualifier (`/pseudo`、`/ribosomal_slippage`、`/circular_RNA` など、名前だけで書くもの) は value を
    省き、`{}` (alias があれば `{"alias": ...}`) で書く。v2 のように `"true"` と書かない。`"true"` と書かれた
    qualifier と区別できなくなるため。
    """

    alias: str | None = None
    value: str | None = None
    # ST.26 の NonEnglishQualifier_value。英語でない言語で書かれた値で、value (英語) と一緒にも、
    # 単独でも書かれる。言語は submission.st26.non_english_language。
    non_english_value: str | None = None

    model_config = ConfigDict(extra="allow")


class Source(BaseModel):
    organism: Organism | None = None
    mol_type: str | None = Field(None, examples=["genomic DNA"])
    qualifiers: dict[str, list[Qualifier]] | None = None

    model_config = ConfigDict(extra="allow")


class SourceFeature(BaseModel):
    """INSDC の source feature。

    entry の main source は、`/focus` か `/transgenic` を持つ source feature である。どちらも無ければ、
    entry の先頭の source feature を main source とする。source feature が 2 つ以上ある entry は、main source に
    `/focus` か `/transgenic` を書く。2 つ目以降の source feature は、配列の一部が別の由来であることを表す
    (`/focus` は別の生物の配列が入り込んだとき、`/transgenic` は別の配列を埋め込んだとき)。

    main source の source は、この entry に限って sequences.common_source を上書きする値である。上書きの単位は
    organism、mol_type、qualifier の名前ごとで、source に無いものは common_source の値を使う。同じ名前の qualifier は
    source の値で置き換え、common_source の値に追記しない。entry 固有の qualifier (`/plasmid`、`/submitter_seqid`
    など) だけを書くときは、organism と mol_type を省いてよい。

    main source でない source feature の source には common_source を重ねない。その source feature の値を全て
    (organism と mol_type を含めて) source に書く。common_source の `/strain` や `/isolate` は、別の由来の領域には
    当てはまらないことがあるためである。

    definition は DEFINITION 行 (ff_definition) をそのまま持つ。`@@[organism]@@` のような template は展開しない。展開は record を読む側が行う。
    definition は main source にだけ書く。
    """

    alias: str | None = None
    location: str | None = Field(None, examples=["1..2277985"])
    source: Source | None = None
    definition: list[str] | None = None

    model_config = ConfigDict(extra="allow")


class St26Sequence(BaseModel):
    """ST.26 の配列 (SequenceData) の 1 つについて、v3 の Entry に置き場の無い値。書かれたまま持つ。"""

    # INSDSeq_moltype。DNA / RNA / AA。source の mol_type からおおむね決まるが、値の無い mol_type を
    # 書いた配列もあり、そこでは mol_type から決められないので、書かれたまま持つ。
    moltype: str | None = Field(None, examples=["AA"])
    # INSDSeq_other-seqids/INSDSeqid。公報と配列番号を指す。JPO から届くファイルでは全ての配列が持ち、
    # 最後の配列番号の前 ("pat|JP|2024048697|A5") はファイルの中で同じ。
    other_seqid: str | None = Field(None, examples=["pat|JP|2024048697|A5|1"])

    model_config = ConfigDict(extra="allow")


class StructuredComment(BaseModel):
    """Trad の ST_COMMENT の 1 つ。tagset_id がブロックの種類で、fields はその中の項目と値。"""

    tagset_id: str | None = Field(None, examples=["Genome-Assembly-Data"])
    fields: dict[str, str] | None = None
    # flat file に項目を書く順。fields は JSON の object で、object は順序を持たない (正準形は key の順に
    # 並べる) ので、書かれた順を残すときはここに項目名を並べる。省いたときは key の順に書く。ここに無い項目は、
    # ここにある項目の後に key の順で書く。fields に無い名前は書かない。
    # 登録された順は決まった 1 つの並びではない ("Assembly Method"、"Genome Coverage"、"Assembly Name" の順も
    # "Assembly Method"、"Assembly Name"、"Genome Coverage" の順もある) ので、tagset_id から決めずに持つ。
    field_order: list[str] | None = Field(
        None, examples=[["Finishing Goal", "Current Finishing Status", "Assembly Method"]]
    )
    # flat file の COMMENT で、このブロックの前に書く comments の数。その entry の COMMENT に書く comments
    # (submission.comments、entries[].comments の順) を先頭から数える。0 は全ての comments より前。
    # 省いたときは全ての comments の後に書く。同じ数のブロックは、sequences.structured_comments、
    # entries[].structured_comments の順で、それぞれ list の順に書く。
    after: int | None = Field(None, ge=0, examples=[0])

    model_config = ConfigDict(extra="allow")


class TpaPrimary(BaseModel):
    """TPA の entry を組み立てた元の配列の 1 区間。flat file の PRIMARY 欄の 1 行。"""

    # この entry の中での範囲 (TPA_SPAN)。
    span: str | None = Field(None, examples=["1-244"])
    # 元の配列 (PRIMARY_IDENTIFIER)。登録者が使った配列を版まで決めて指すので、版を付けて書く。
    # INSDC の配列でないもの (Trace Archive の "TI123456789" など) も書かれる。
    primary_identifier: str | None = Field(None, examples=["AABS01000685.1"])
    # 元の配列の中での範囲 (PRIMARY_SPAN)。
    primary_span: str | None = Field(None, examples=["29113-29356"])
    # 元の配列の相補鎖を使ったとき true (COMP 列の "c")。省いたときと false は、どちらも相補鎖でないこと
    # (COMP 列が空) を表す。COMP 列は "c" か空のどちらかなので、文字でなく真偽値で持つ。
    complement: bool | None = None

    model_config = ConfigDict(extra="allow")


class Entry(BaseModel):
    # 版 (".1") を含まない。配列の版は、公開のたびに登録システムが前に公開した配列と比べて決めるので、
    # 公開状態や日付と同じく record に入れない。alias は登録者が付けた名前。
    accession: str | None = Field(None, examples=["AB123456"])
    # accession 以外の識別子。この entry にまとめられて使われなくなった accession (flat file の ACCESSION 行の
    # 2 つ目以降) を type "secondary" で、flat file に書く順に置く。
    # ACCESSION 行にはセットの master も書かれるが、ここには置かない。
    # - WGS / TSA / TLS の entry ("BBYQ01000001"): master ("BBYQ01000000") は自分の accession から決まる。
    # - CON の entry ("DG000121"): 属する WGS のセットの master ("BFBW01000000") は自分の accession から
    #   決まらない。識別子ではなく別のものとの関係なので、relations に part_of で置く (target は
    #   {"db": "insdc", "id": "BFBW01000000"})。entry から insdc への part_of は、この用途にだけ使う。
    #   source は entry。record の CON の entry が全て同じセットに属するときは、source を省いて
    #   (record 全体を起点にして) 1 つだけ書いてよい。
    identifiers: list[Identifier] | None = None
    alias: str | None = Field(None, examples=["contig_001"])
    name: str | None = None
    type: str | None = Field(None, examples=["chromosome"])
    topology: str | None = Field(None, examples=["circular"])
    # GenBank の division。
    division: str | None = Field(None, examples=["BCT"])
    # 配列の完成度 ("complete" / "nearly complete" / "partial")。DEFINITION 行の文言を決めるのに使う。
    # 名前は DDBJ の DEFINITION 行の構築指標の completeness code から取った。公開状態 (status) とは別。
    completeness: str | None = Field(None, examples=["complete"])
    sequence: str | None = None
    # ほかの entry を並べて組み立てた entry (CON) の、並べ方。flat file の CONTIG 欄の join(...) を、改行と
    # 字下げを除いて持つ。こういう entry は sequence を持たない。
    # 相手の配列は accession で指し、accession が付く前は alias で指す。版は付けない: flat file にするときに、
    # 登録システムがそのとき公開している版を付ける。相手が直されても、この値は古くならない。
    # 元になった AGP は record に入れない (ファイルとして別に持つ)。
    contig: str | None = Field(None, examples=["join(BAAA01000001:1..5000,gap(100),complement(BAAA01000002:1..3200))"])
    # TPA の entry を組み立てた元の配列。flat file の PRIMARY 欄に書かれた順。
    tpa_primary: list[TpaPrimary] | None = None
    comments: list[str] | None = None
    # この entry にだけ付く ST_COMMENT。entry ごとに値が違うもの (ウイルスの配列をまとめて登録したときの
    # Coverage など) を置く。ブロックは分けない: 項目が 1 つでも entry ごとに違うブロックは、共通の項目も含めて
    # 丸ごとここに置き、sequences.structured_comments には置かない。同じ tagset_id を両方に置いても合わせて
    # 1 つにはせず、flat file には 2 つのブロックとして出る。
    # flat file の COMMENT は、comments (submission、entry の順)、sequences.structured_comments、これ、の順。
    # ブロックを comments より前や間に書くときは、そのブロックの after に前に書く comments の数を置く。
    structured_comments: list[StructuredComment] | None = None
    # この entry にだけ付く KEYWORD。flat file の KEYWORDS 欄は、sequences.keywords の後にこれを続けたもの。
    # common_source と違って足すだけで、sequences.keywords の値を entry で取り消すことはできない。
    # 両方にある値は 1 度だけ書く。
    keywords: list[str] | None = Field(None, examples=[["HTG", "HTGS_PHASE1"]])
    # この entry にだけ付く論文。flat file の REFERENCE は、1 つ目 (Direct Submission) の後に
    # sequences.publications、その後にこれを続けたもの。keywords と同じく足すだけで、取り消すことはできない。
    # feature の `/citation` の番号 ("[2]") は、この順に 1 から数えた REFERENCE の番号である。同じ論文が
    # 両方にあっても除かずに数える。したがって sequences.publications に論文を足すと、entry の論文の番号が
    # 全て 1 つずれる。`/citation` を持つ record では、番号も合わせて直す。
    publications: list[Publication] | None = None
    # この entry の登録者。submission.submitters と違う entry にだけ置く。置いた entry では、flat file の
    # REFERENCE の 1 つ目 ("Direct Submission") を submission.submitters でなくこれから作る。keywords や
    # publications と違って足すのではなく、丸ごと置き換える: 一部だけ違うときも全員を書く。
    # 1 つの登録の entry は登録者が同じなのが普通で、新しい record には要らない。同じセット (WGS / TSA / TLS)
    # の中で entry によって登録者が違う既存のデータを、違うまま持つためにある (セットは 1 つの record なので、
    # 登録者ごとに record を分けられない)。連絡先が role が "contact" の人なのは submission.submitters と同じ。
    submitters: list[Person] | None = None
    source_features: list[SourceFeature] | None = None
    st26: St26Sequence | None = None

    model_config = ConfigDict(extra="allow")


class Sequences(BaseModel):
    seq_prefix: str | None = Field(None, examples=["contig"])
    # 全ての entry の main source に共通する値。main source でない source feature には重ねない (SourceFeature)。
    # Sample.organism とは別に持つ。
    common_source: Source | None = None
    entries: list[Entry] | None = None
    # 全ての entry に共通の ST_COMMENT。entry ごとに違うものは entries[].structured_comments に置く。
    structured_comments: list[StructuredComment] | None = None
    # Trad の KEYWORD。flat file では全ての entry の KEYWORDS 欄になる ("WGS"、"STANDARD_DRAFT" など)。
    # BioProject の keyword (projects[].keywords) とは別。entry ごとに違うものは entries[].keywords に置く。
    keywords: list[str] | None = Field(None, examples=[["WGS", "STANDARD_DRAFT"]])
    # 配列についての論文。flat file では全ての entry の REFERENCE になる。順序は保つ (feature の `/citation` が
    # REFERENCE を番号で指す。数え方は Entry.publications)。ただし REFERENCE の 1 つ目
    # ("Direct Submission") は論文でないのでここに置かない。登録システムが登録者 (submission.submitters。
    # entry が submitters を持つときは entries[].submitters) と登録日から作る。
    # BioProject の論文 (projects[].publications) とは別で、project の論文が配列の REFERENCE になるとは
    # 限らない。entry ごとに違うものは entries[].publications に置く。
    publications: list[Publication] | None = None
    attributes: list[Attribute] | None = None

    model_config = ConfigDict(extra="allow")


# === Features ===


class Feature(BaseModel):
    alias: str | None = None
    type: str | None = Field(None, examples=["CDS"])
    location: str | None = Field(None, examples=["1..2277985"])
    # この feature が載る Entry の alias。
    sequence_id: str | None = None
    qualifiers: dict[str, list[Qualifier]] | None = None
    locus_tag_id: str | None = None
    # GFF の source 列・score 列・phase 列 (0 / 1 / 2)。phase は INSDC の /codon_start と対応する (phase 0 が codon_start 1)。
    source_tool: str | None = None
    score: float | None = None
    phase: int | None = None
    # GFF の Parent 属性。親の Feature の alias。
    parent_ids: list[str] | None = None

    model_config = ConfigDict(extra="allow")


# === Assembly ===


class Assembly(BaseModel):
    accession: str | None = Field(None, examples=["GCA_000001405.29"])
    alias: str | None = None
    title: str | None = None
    name: str | None = None
    description: str | None = None
    assembly_level: str | None = Field(None, examples=["contig"])
    genome_representation: str | None = Field(None, examples=["full"])
    attributes: list[Attribute] | None = None

    model_config = ConfigDict(extra="allow")


# === Dataset ===


class Dataset(BaseModel):
    """JGA の dataset。含む run / analysis と従う policy は relations で指す。"""

    accession: str | None = Field(None, examples=["JGAD000001"])
    alias: str | None = None
    title: str | None = None
    description: str | None = None
    dataset_types: list[str] | None = None
    attributes: list[Attribute] | None = None

    model_config = ConfigDict(extra="allow")


# === Access Control ===


class Policy(BaseModel):
    accession: str | None = Field(None, examples=["JGAP000001"])
    alias: str | None = None
    title: str | None = None
    policy_text: str | None = None
    policy_url: str | None = None
    attributes: list[Attribute] | None = None

    model_config = ConfigDict(extra="allow")


class Dac(BaseModel):
    accession: str | None = Field(None, examples=["JGAC000001"])
    alias: str | None = None
    contacts: list[Person] | None = None
    attributes: list[Attribute] | None = None

    model_config = ConfigDict(extra="allow")


class AccessControl(BaseModel):
    """JGA の policy と DAC。"""

    policy: Policy | None = None
    dac: Dac | None = None

    model_config = ConfigDict(extra="allow")


# === Relations ===


class RelationSource(BaseModel):
    """関係の起点。type はオブジェクトの種類で、record のキーの単数形 ("sample"、"analysis"、"policy" など)。

    record 内のオブジェクトを accession で指し、accession が無ければ alias で指す。
    SRA の alias は record の中でも一意とは限らないので、accession が無く alias も
    一意でないときは、その種類の list で同じ alias を持つものの中での位置 (書かれた順、
    0 始まり) を index に書く。list 全体の中の位置ではない。alias は前後の空白を除き、
    続く空白を 1 つとみなして比べ、alias の無いものどうしも同じ alias を持つものとして数える。
    """

    type: str | None = Field(None, examples=["sample"])
    alias: str | None = None
    accession: str | None = None
    index: int | None = Field(None, ge=0)

    model_config = ConfigDict(extra="allow")


class RelationTarget(BaseModel):
    """関係の相手。

    db が外部 DB の名前なら、id はその DB での番号。
    db がオブジェクトの種類 (RelationSource.type と同じ名前) なら、相手はその種類の
    オブジェクトで、id は alias、accession は accession。相手がこの record の中に
    あるかどうかは表さず、読む側が accession か (center_name, alias) で探す。
    ただし、相手がこの record の中にあり、accession が無く alias も一意でないときは、
    その種類の list で同じ alias を持つものの中での位置 (書かれた順、0 始まり) を index に書く。
    SRA の参照は refname と accession を同時に書けるので、片方に寄せると戻せない。
    center_name は alias の名前空間(SRA の refcenter)。
    """

    url: str | None = None
    db: str | None = Field(None, examples=["biosample"])
    id: str | None = Field(None, examples=["SAMD00123456"])
    accession: str | None = None
    center_name: str | None = None
    identifiers: list[Identifier] | None = None
    index: int | None = Field(None, ge=0)

    model_config = ConfigDict(extra="allow")


class Relation(BaseModel):
    """オブジェクトの間の関係と、外部への参照。

    type は "reference" (URL)、"xref" (外部 DB)、"part_of"、"child_of"、"derived_from"、"related_to"、"governed_by"、"managed_by"、"contains"。
    source を省くと、record 全体が起点になる。
    """

    type: str | None = Field(None, examples=["child_of"])
    source: RelationSource | None = None
    target: RelationTarget | None = None
    label: str | None = None
    properties: dict[str, str] | None = None

    model_config = ConfigDict(extra="allow")


# === DdbjRecord ===


class DdbjRecord(BaseModel):
    # この型が読むのは v3 の record だけ。型に無いキーを受け取るので、別の major の record を v3 として
    # 読んでしまわないように、schema_version の値で止める。
    schema_version: Literal["v3"] | None = Field(None, examples=["v3"])
    provenance: Provenance | None = None
    submission: Submission | None = None
    projects: list[Project] | None = None
    samples: list[Sample] | None = None
    experiments: list[Experiment] | None = None
    runs: list[Run] | None = None
    analyses: list[Analysis] | None = None
    sequences: Sequences | None = None
    features: list[Feature] | None = None
    assembly: Assembly | None = None
    datasets: list[Dataset] | None = None
    relations: list[Relation] | None = None
    access_control: AccessControl | None = None
    array_design: ArrayDesign | None = None

    model_config = ConfigDict(extra="allow")
