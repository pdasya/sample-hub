"""Add quantities and units"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c6d15f0b83ae"
down_revision: str | None = "22a9b30c46a7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Code, name, and the units as symbol, factor and offset: SI = value * factor + offset. The first
# unit of each quantity is the one that screens show.
QUANTITIES: list[tuple[str, str, list[tuple[str, str, str]]]] = [
    ("number", "Number", [("1", "1", "0"), ("%", "0.01", "0")]),
    ("temperature", "Temperature", [("K", "1", "0"), ("°C", "1", "273.15")]),
    (
        "temperature_rate",
        "Heating or cooling rate",
        [
            # 1/60 and 1/3600, to more digits than double precision has.
            ("K/min", "0.016666666666666666666667", "0"),
            ("K/h", "0.00027777777777777777777778", "0"),
            ("K/s", "1", "0"),
        ],
    ),
    (
        "time",
        "Time",
        [("h", "3600", "0"), ("min", "60", "0"), ("s", "1", "0"), ("d", "86400", "0")],
    ),
    ("mass", "Mass", [("g", "0.001", "0"), ("mg", "0.000001", "0"), ("kg", "1", "0")]),
    (
        "length",
        "Length",
        [
            ("mm", "0.001", "0"),
            ("cm", "0.01", "0"),
            ("µm", "0.000001", "0"),
            ("nm", "0.000000001", "0"),
            ("m", "1", "0"),
        ],
    ),
    (
        "lattice_parameter",
        "Lattice parameter",
        [
            ("Å", "0.0000000001", "0"),
            ("nm", "0.000000001", "0"),
            ("pm", "0.000000000001", "0"),
            ("m", "1", "0"),
        ],
    ),
    # 180° are π.
    ("angle", "Angle", [("°", "0.017453292519943295769237", "0"), ("rad", "1", "0")]),
    ("density", "Density", [("g/cm³", "1000", "0"), ("kg/m³", "1", "0")]),
    (
        "pressure",
        "Pressure",
        [
            ("MPa", "1000000", "0"),
            ("kPa", "1000", "0"),
            ("bar", "100000", "0"),
            ("mbar", "100", "0"),
            ("Pa", "1", "0"),
        ],
    ),
    ("electric_current", "Electric current", [("A", "1", "0"), ("mA", "0.001", "0")]),
    ("voltage", "Voltage", [("V", "1", "0"), ("mV", "0.001", "0")]),
    ("magnetic_field", "Magnetic field", [("T", "1", "0"), ("mT", "0.001", "0")]),
    (
        "seebeck_coefficient",
        "Seebeck coefficient",
        [("µV/K", "0.000001", "0"), ("V/K", "1", "0")],
    ),
    (
        "electrical_resistivity",
        "Electrical resistivity",
        [
            ("µΩ·m", "0.000001", "0"),
            ("mΩ·cm", "0.00001", "0"),
            ("µΩ·cm", "0.00000001", "0"),
            ("Ω·m", "1", "0"),
        ],
    ),
    (
        "electrical_conductivity",
        "Electrical conductivity",
        [("S/cm", "100", "0"), ("S/m", "1", "0")],
    ),
    (
        "power_factor",
        "Power factor",
        [
            ("µW/(cm·K²)", "0.0001", "0"),
            ("mW/(m·K²)", "0.001", "0"),
            ("W/(m·K²)", "1", "0"),
        ],
    ),
    ("thermal_conductivity", "Thermal conductivity", [("W/(m·K)", "1", "0")]),
    (
        "thermal_diffusivity",
        "Thermal diffusivity",
        [("mm²/s", "0.000001", "0"), ("cm²/s", "0.0001", "0"), ("m²/s", "1", "0")],
    ),
    (
        "specific_heat_capacity",
        "Specific heat capacity",
        [("J/(g·K)", "1000", "0"), ("J/(kg·K)", "1", "0")],
    ),
    ("hall_coefficient", "Hall coefficient", [("cm³/C", "0.000001", "0"), ("m³/C", "1", "0")]),
    (
        "carrier_concentration",
        "Carrier concentration",
        [("cm⁻³", "1000000", "0"), ("m⁻³", "1", "0")],
    ),
    (
        "carrier_mobility",
        "Carrier mobility",
        [("cm²/(V·s)", "0.0001", "0"), ("m²/(V·s)", "1", "0")],
    ),
    (
        "energy",
        "Energy",
        [
            # The elementary charge in coulombs, exact since the SI of 2019.
            ("eV", "0.0000000000000000001602176634", "0"),
            ("meV", "0.0000000000000000000001602176634", "0"),
            ("J", "1", "0"),
        ],
    ),
]


def _one_line(column: str, max_length: int) -> str:
    return (
        f"char_length({column}) BETWEEN 1 AND {max_length}"
        f" AND {column} !~ '^[[:space:]]|[[:space:]]$|[[:cntrl:]]'"
    )


def upgrade() -> None:
    op.create_table(
        "quantities",
        sa.Column("code", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.CheckConstraint("code ~ '^[a-z]+(_[a-z]+)*$'", name=op.f("quantities_code_check")),
        sa.CheckConstraint(_one_line("name", 200), name=op.f("quantities_name_check")),
        sa.PrimaryKeyConstraint("id", name=op.f("quantities_pkey")),
        sa.UniqueConstraint("code", name=op.f("quantities_code_key")),
    )
    op.create_table(
        "units",
        sa.Column("quantity_id", sa.Uuid(), nullable=False),
        sa.Column("symbol", sa.Text(), nullable=False),
        sa.Column("si_factor", sa.Numeric(), nullable=False),
        sa.Column("si_offset", sa.Numeric(), server_default=sa.text("0"), nullable=False),
        sa.Column("is_default", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.CheckConstraint(_one_line("symbol", 40), name=op.f("units_symbol_check")),
        sa.CheckConstraint(
            r"symbol IS NFC NORMALIZED AND symbol !~ '\u03BC'",
            name=op.f("units_symbol_characters_check"),
        ),
        sa.CheckConstraint(
            "si_factor > 0 AND si_factor < 'Infinity'", name=op.f("units_si_factor_check")
        ),
        sa.CheckConstraint(
            "si_offset NOT IN ('NaN', 'Infinity', '-Infinity')",
            name=op.f("units_si_offset_check"),
        ),
        sa.ForeignKeyConstraint(
            ["quantity_id"],
            ["quantities.id"],
            name=op.f("units_quantity_id_fkey"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("units_pkey")),
        sa.UniqueConstraint("quantity_id", "symbol", name=op.f("units_quantity_id_symbol_key")),
    )
    op.create_index(
        "units_default_key",
        "units",
        ["quantity_id"],
        unique=True,
        postgresql_where=sa.text("is_default"),
    )
    op.execute("GRANT SELECT ON quantities, units TO sample_hub_api")
    _add_quantities()
    _replace_unit_of_parameters()
    _add_value_si()


def _add_quantities() -> None:
    connection = op.get_bind()
    for code, name, units in QUANTITIES:
        quantity_id = connection.scalar(
            sa.text("INSERT INTO quantities (code, name) VALUES (:code, :name) RETURNING id"),
            {"code": code, "name": name},
        )
        for position, (symbol, factor, offset) in enumerate(units):
            connection.execute(
                sa.text(
                    "INSERT INTO units (quantity_id, symbol, si_factor, si_offset, is_default)"
                    " VALUES (:quantity_id, :symbol, CAST(:factor AS numeric),"
                    " CAST(:offset AS numeric), :is_default)"
                ),
                {
                    "quantity_id": quantity_id,
                    "symbol": symbol,
                    "factor": factor,
                    "offset": offset,
                    "is_default": position == 0,
                },
            )


def _replace_unit_of_parameters() -> None:
    op.add_column("series_parameters", sa.Column("unit_id", sa.Uuid(), nullable=True))
    # A symbol that several quantities share, such as nm, does not say which one was meant.
    op.execute(
        """
        UPDATE series_parameters SET unit_id = units.id
        FROM units
        WHERE units.symbol =
                replace(normalize(coalesce(series_parameters.unit, '1'), NFC), U&'\\03BC', 'µ')
            AND (SELECT count(*) FROM units AS same WHERE same.symbol = units.symbol) = 1
        """
    )
    op.execute(
        """
        DO $$ BEGIN
            IF EXISTS (SELECT FROM series_parameters WHERE unit_id IS NULL) THEN
                RAISE EXCEPTION 'Units of series parameters that fit no single quantity: %',
                    (SELECT string_agg(DISTINCT unit, ', ') FROM series_parameters
                     WHERE unit_id IS NULL);
            END IF;
        END $$
        """
    )
    op.alter_column("series_parameters", "unit_id", nullable=False)
    op.create_foreign_key(
        op.f("series_parameters_unit_id_fkey"),
        "series_parameters",
        "units",
        ["unit_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_index(op.f("series_parameters_unit_id_idx"), "series_parameters", ["unit_id"])
    op.drop_column("series_parameters", "unit")


def _add_value_si() -> None:
    op.add_column("sample_parameter_values", sa.Column("value_si", sa.Double(), nullable=True))
    # Runs on every change of a row, so that the two values cannot differ, whoever writes them. The
    # search path is fixed because pg_dump empties it, and a temporary table must not replace units.
    op.execute(
        """
        CREATE FUNCTION set_value_si() RETURNS trigger LANGUAGE plpgsql
        SET search_path = public, pg_temp AS $$
        BEGIN
            SELECT NEW.value * units.si_factor + units.si_offset INTO NEW.value_si
            FROM series_parameters JOIN units ON units.id = series_parameters.unit_id
            WHERE series_parameters.id = NEW.parameter_id;
            RETURN NEW;
        END $$
        """
    )
    op.execute(
        "CREATE TRIGGER set_value_si BEFORE INSERT OR UPDATE ON sample_parameter_values"
        " FOR EACH ROW EXECUTE FUNCTION set_value_si()"
    )
    op.execute("UPDATE sample_parameter_values SET value = value")
    op.alter_column("sample_parameter_values", "value_si", nullable=False)


def downgrade() -> None:
    op.execute(
        """
        DO $$ BEGIN
            IF EXISTS (
                SELECT FROM series_parameters JOIN units ON units.id = unit_id
                WHERE (SELECT count(*) FROM units AS same WHERE same.symbol = units.symbol) > 1
            ) THEN
                RAISE EXCEPTION 'The symbol alone would not say which quantity a parameter has';
            END IF;
        END $$
        """
    )
    op.execute("DROP TRIGGER set_value_si ON sample_parameter_values")
    op.execute("DROP FUNCTION set_value_si()")
    op.drop_column("sample_parameter_values", "value_si")
    op.add_column("series_parameters", sa.Column("unit", sa.Text(), nullable=True))
    op.execute(
        "UPDATE series_parameters SET unit = nullif(units.symbol, '1')"
        " FROM units WHERE units.id = series_parameters.unit_id"
    )
    op.create_check_constraint(
        op.f("series_parameters_unit_check"), "series_parameters", _one_line("unit", 40)
    )
    op.drop_index(op.f("series_parameters_unit_id_idx"), table_name="series_parameters")
    op.drop_column("series_parameters", "unit_id")
    op.drop_table("units")
    op.drop_table("quantities")
