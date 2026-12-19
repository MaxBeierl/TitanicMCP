from sqlalchemy import BigInteger, Column, Float, MetaData, Table, Text, case, func, select

metadata = MetaData()

observation = Table(
    "Observation",
    metadata,
    Column("survived", BigInteger),
    Column("age", Float),
    Column("fare", Float),
    Column("sex_id", BigInteger),
    Column("class_id", BigInteger),
    Column("embark_town_id", BigInteger),
)
sex = Table("Sex", metadata, Column("sex_id", BigInteger), Column("sex", Text))
pclass = Table("Class", metadata, Column("class_id", BigInteger), Column("class", Text))
embark_town = Table(
    "EmbarkTown", metadata, Column("embark_town_id", BigInteger), Column("embark_town", Text)
)

age = observation.c.age

# One flat row per passenger hides the joins from the mappers. Derived columns are computed once
# here, so GROUP BY can refer to a plain column instead of repeating an expression with parameters.
PASSENGERS = (
    select(
        pclass.c["class"].label("pclass"),
        sex.c.sex,
        # The database stores an unknown town as an empty string
        func.nullif(embark_town.c.embark_town, "").label("embarked"),
        age,
        # See "Domain specific questions" in docs/architecture.md; an unknown age gives null
        case((age < 18, "child"), (age < 60, "adult"), (age >= 60, "senior")).label("age_group"),
        observation.c.survived,
        observation.c.fare,
    )
    .select_from(
        observation.outerjoin(pclass, observation.c.class_id == pclass.c.class_id)
        .outerjoin(sex, observation.c.sex_id == sex.c.sex_id)
        .outerjoin(embark_town, observation.c.embark_town_id == embark_town.c.embark_town_id)
    )
    .subquery("passengers")
)
