import pandas as pd
import sqlalchemy as sa
import psycopg2
import time

from .config import *


class DB_handler:

    def __init__(self):
        self.__AN_engine = None
        self._verified_tables = set()

    def __del__(self):
        if self.__AN_engine:
            self.__AN_engine.dispose()

    # ----------------------------------------------------
    # Create SQLAlchemy Engine
    # ----------------------------------------------------
    def __create_engine(self, database):

        connection_string = (
            f"postgresql+psycopg2://{User}:{Password}@{Server}:5439/{database}"
        )

        engine = sa.create_engine(
            connection_string,
            connect_args={
                "sslmode": "require"
            },
            isolation_level="AUTOCOMMIT",
            pool_pre_ping=True,
            future=True,
        )

        return engine

    # ----------------------------------------------------
    # Analyst DB
    # ----------------------------------------------------
    def __connectToAN_DB(self):

        if self.__AN_engine is None:
            self.__AN_engine = self.__create_engine("dwh_ds")

        return self.__AN_engine

    # ----------------------------------------------------
    # BI DB
    # ----------------------------------------------------
    def __connectToBI_DB(self):

        return self.__create_engine("dwh")

    # ----------------------------------------------------
    # Read SQL file
    # ----------------------------------------------------
    def _read_sql(self, sql):

        if sql.lower().endswith(".sql"):
            with open(sql, "r", encoding="utf-8") as f:
                sql = f.read()

        return sql

    # ----------------------------------------------------
    # BI Query
    # ----------------------------------------------------
    def GetDataFromBI(self, SQL_Query):

        SQL_Query = self._read_sql(SQL_Query)

        start = time.time()

        engine = self.__connectToBI_DB()

        try:
            with engine.connect() as conn:

                df = pd.read_sql_query(
                    sa.text(SQL_Query),
                    conn,
                )

            print(f"Executed in {time.time()-start:.2f} seconds")

            return df

        except Exception as e:
            raise Exception(f"BI query failed:\n{e}")

        finally:
            engine.dispose()

    # ----------------------------------------------------
    # Analyst Query
    # ----------------------------------------------------
    def GetDataFromAnalistsDB(self, SQL_Query):

        SQL_Query = self._read_sql(SQL_Query)

        start = time.time()

        engine = self.__connectToAN_DB()

        try:
            with engine.connect() as conn:

                df = pd.read_sql_query(
                    sa.text(SQL_Query),
                    conn,
                )

            print(f"Executed in {time.time()-start:.2f} seconds")

            return df

        except Exception as e:
            raise Exception(f"Analyst DB query failed:\n{e}")

    # ----------------------------------------------------
    # Insert DataFrame
    # ----------------------------------------------------
    def InsertDataToAnalistsDB(
        self,
        dataframe,
        table_name,
        if_exists="append",
        index=False,
    ):

        if not isinstance(dataframe, pd.DataFrame):
            raise TypeError("dataframe must be a pandas DataFrame")

        if dataframe.empty:
            raise ValueError("DataFrame is empty")

        table_name = table_name.lower()

        engine = self.__connectToAN_DB()

        try:

            with engine.begin() as conn:

                dataframe.to_sql(
                    name=table_name,
                    con=conn,
                    if_exists=if_exists,
                    index=index,
                    method="multi",
                    chunksize=1000,
                )

            return True

        except Exception as e:
            raise Exception(f"Insert failed:\n{e}")
