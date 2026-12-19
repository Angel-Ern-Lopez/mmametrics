"""SQLAlchemy ORM models for the MMAmetrics database.

The schema is organized around these entities:

    Promotion ──< Event ──< Fight ──< FightParticipant >── Fighter
                                            │                 │
                                            └──< RoundStats   └──< FighterSourceId

Data is ingested from one or more external sources (scraped sites, APIs).
Rows that come from a source carry a ``source`` name and the ``external_id``
that source uses, so re-ingesting the same record updates it instead of
creating a duplicate. Fighters can appear in several sources, so their
external IDs are kept in a separate table (:class:`FighterSourceId`).
"""

from datetime import date

from sqlalchemy import ForeignKey, ForeignKeyConstraint, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from db.database import Base


class Promotion(Base):
    """An MMA promotion (organization) that runs events, e.g. the UFC.

    Attributes:
        id: Surrogate primary key.
        name: Full promotion name, e.g. "Ultimate Fighting Championship". Unique.
        short_name: Optional abbreviation, e.g. "UFC". Unique when set.
    """

    __tablename__ = "promotions"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique = True)
    short_name: Mapped[str | None] = mapped_column(String(20), unique = True)

class Fighter(Base):
    """A fighter, with physical attributes and a cached professional record.

    A fighter's identity is not tied to one source; the IDs each source uses
    for this fighter are stored in :class:`FighterSourceId`.

    Attributes:
        id: Surrogate primary key.
        name: Full name as displayed.
        nickname: Ring nickname, if any.
        date_of_birth: Date of birth, if known.
        height_in: Height in inches.
        weight_lbs: Weight in pounds as reported by the source (not
            necessarily a weigh-in for any specific fight).
        reach_in: Reach in inches.
        stance: Fighting stance, e.g. "Orthodox", "Southpaw", "Switch".
        pro_wins: Professional wins.
        pro_losses: Professional losses.
        pro_draws: Professional draws.
        pro_no_contests: Professional no-contests.
        pro_record_as_of: Date the ``pro_*`` counts were last updated. The
            record covers the fighter's whole career, including fights not
            stored in this database, so it can differ from a count of their
            :class:`FightParticipant` rows.
    """

    __tablename__ = "fighters"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    nickname: Mapped[str | None] = mapped_column(String(100))
    date_of_birth: Mapped[date | None]
    height_in: Mapped[float | None]
    weight_lbs: Mapped[float | None]
    reach_in: Mapped[float | None]
    stance: Mapped[str | None] = mapped_column(String(20))

    pro_wins: Mapped[int] = mapped_column(default=0)
    pro_losses: Mapped[int] = mapped_column(default=0)
    pro_draws: Mapped[int] = mapped_column(default=0)
    pro_no_contests: Mapped[int] = mapped_column(default=0)
    pro_record_as_of: Mapped[date | None]

class FighterSourceId(Base):
    """Maps a :class:`Fighter` to the ID an external source uses for them.

    One fighter can have many rows here (one per source, or more if a source
    has duplicate profiles). Each ``(source, external_id)`` pair is unique, so
    it identifies at most one fighter.

    Attributes:
        id: Surrogate primary key.
        fighter_id: The fighter this ID belongs to. Indexed.
        source: Name of the data source, e.g. "ufcstats".
        external_id: The fighter's ID within ``source``.
    """

    __tablename__ = "fighter_source_ids"
    __table_args__ = (UniqueConstraint("source", "external_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    fighter_id: Mapped[int] = mapped_column(ForeignKey("fighters.id"), index=True)
    source: Mapped[str] = mapped_column(String(30))
    external_id: Mapped[str] = mapped_column(String(64))

class Event(Base):
    """A single fight card held by a :class:`Promotion` on a given date.

    Each ``(source, external_id)`` pair is unique.

    Attributes:
        id: Surrogate primary key.
        promotion_id: The promotion that held the event.
        name: Event name, e.g. "UFC 300: Pereira vs. Hill".
        event_date: Date the event took place. Indexed for date-range queries.
        location: Venue and/or city, if known.
        source: Name of the data source this event was ingested from.
        external_id: The event's ID within ``source``.
    """

    __tablename__ = "events"
    __table_args__ = (UniqueConstraint("source", "external_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    promotion_id: Mapped[int] = mapped_column(ForeignKey("promotions.id"))
    name: Mapped[str] = mapped_column(String(200))
    event_date: Mapped[date] = mapped_column(index=True)
    location: Mapped[str | None] = mapped_column(String(200))

    source: Mapped[str] = mapped_column(String(30))
    external_id: Mapped[str] = mapped_column(String(64))


class Fight(Base):
    """A single bout on an :class:`Event` and how it ended.

    The fighters in the bout and their results are stored in
    :class:`FightParticipant`. Each ``(source, external_id)`` pair is unique.

    Attributes:
        id: Surrogate primary key.
        event_id: The event the fight took place on. Indexed.
        weight_class: Division the bout was contested at, e.g. "Lightweight".
        method: How the fight ended, e.g. "KO/TKO", "Submission", "Decision".
        method_detail: More detail on the finish, e.g. "Rear Naked Choke" or
            "Unanimous".
        end_round: Round in which the fight ended (1-based).
        end_time_seconds: Time elapsed in ``end_round`` when the fight
            ended, in seconds (not total fight time).
        scheduled_rounds: Number of rounds the fight was scheduled for,
            typically 3 or 5.
        is_title_fight: Whether a championship was at stake.
        has_stats: Whether per-round statistics (:class:`RoundStats`) are
            available for this fight.
        source: Name of the data source this fight was ingested from.
        external_id: The fight's ID within ``source``.
    """

    __tablename__ = "fights"
    __table_args__ = (UniqueConstraint("source", "external_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id"), index=True)
    weight_class: Mapped[str | None] = mapped_column(String(50))
    method: Mapped[str | None] = mapped_column(String(50))
    method_detail: Mapped[str | None] = mapped_column(String(100))
    end_round: Mapped[int | None]
    end_time_seconds: Mapped[int | None]
    scheduled_rounds: Mapped[int | None]
    is_title_fight: Mapped[bool] = mapped_column(default=False)
    has_stats: Mapped[bool] = mapped_column(default=False)

    source: Mapped[str] = mapped_column(String(30))
    external_id: Mapped[str] = mapped_column(String(64))

class FightParticipant(Base):
    """Links a :class:`Fighter` to a :class:`Fight`, with their result.

    A fight normally has two rows here, one per fighter. The composite
    primary key ``(fight_id, fighter_id)`` stops a fighter from appearing
    twice in the same fight.

    Attributes:
        fight_id: The fight. Part of the primary key.
        fighter_id: The fighter. Part of the primary key; also indexed on
            its own for looking up a fighter's fight history.
        corner: Corner the fighter was assigned, e.g. "red" or "blue", if
            known.
        result: This fighter's outcome, e.g. "W", "L", "D" or "NC".
    """

    __tablename__ = "fight_participants"

    fight_id: Mapped[int] = mapped_column(ForeignKey("fights.id"), primary_key=True)
    fighter_id: Mapped[int] = mapped_column(
        ForeignKey("fighters.id"), primary_key=True, index=True
    )
    corner: Mapped[str | None] = mapped_column(String(10))
    result: Mapped[str] = mapped_column(String(10))


class RoundStats(Base):
    """One fighter's statistics for one round of a fight.

    Keyed by ``(fight_id, fighter_id, round)``. The ``(fight_id, fighter_id)``
    pair is a foreign key to :class:`FightParticipant`, so stats can only be
    recorded for a fighter who took part in that fight.

    Significant strikes are broken down two ways, each adding up to the
    ``sig_str_*`` totals:

    * by target: ``head_*``, ``body_*``, ``leg_*``
    * by position: ``distance_*``, ``clinch_*``, ``ground_*``

    Attributes:
        fight_id: The fight. Part of the primary key.
        fighter_id: The fighter these stats belong to. Part of the primary key.
        round: Round number (1-based). Part of the primary key.
        knockdowns: Knockdowns scored by this fighter.
        sig_str_landed: Significant strikes landed.
        sig_str_attempted: Significant strikes attempted.
        total_str_landed: All strikes landed, significant or not.
        total_str_attempted: All strikes attempted, significant or not.
        takedowns_landed: Takedowns completed.
        takedowns_attempted: Takedowns attempted.
        sub_attempts: Submission attempts.
        reversals: Reversals (sweeps to a better position).
        control_seconds: Time spent in a controlling position, in seconds.
        head_landed: Significant strikes landed to the head.
        head_attempted: Significant strikes attempted to the head.
        body_landed: Significant strikes landed to the body.
        body_attempted: Significant strikes attempted to the body.
        leg_landed: Significant strikes landed to the legs.
        leg_attempted: Significant strikes attempted to the legs.
        distance_landed: Significant strikes landed at distance.
        distance_attempted: Significant strikes attempted at distance.
        clinch_landed: Significant strikes landed in the clinch.
        clinch_attempted: Significant strikes attempted in the clinch.
        ground_landed: Significant strikes landed on the ground.
        ground_attempted: Significant strikes attempted on the ground.
    """

    __tablename__ = "round_stats"
    __table_args__ = (
        ForeignKeyConstraint(
            ["fight_id", "fighter_id"],
            ["fight_participants.fight_id", "fight_participants.fighter_id"],
        ),
    )

    fight_id: Mapped[int] = mapped_column(primary_key=True)
    fighter_id: Mapped[int] = mapped_column(primary_key=True)
    round: Mapped[int] = mapped_column(primary_key=True)

    knockdowns: Mapped[int]
    sig_str_landed: Mapped[int]
    sig_str_attempted: Mapped[int]
    total_str_landed: Mapped[int]
    total_str_attempted: Mapped[int]
    takedowns_landed: Mapped[int]
    takedowns_attempted: Mapped[int]
    sub_attempts: Mapped[int]
    reversals: Mapped[int]
    control_seconds: Mapped[int]

    head_landed: Mapped[int]
    head_attempted: Mapped[int]
    body_landed: Mapped[int]
    body_attempted: Mapped[int]
    leg_landed: Mapped[int]
    leg_attempted: Mapped[int]

    distance_landed: Mapped[int]
    distance_attempted: Mapped[int]
    clinch_landed: Mapped[int]
    clinch_attempted: Mapped[int]
    ground_landed: Mapped[int]
    ground_attempted: Mapped[int]
