# script:
# what it is for:
# created by:
# date:
# updated:
# outputs:


############# Logger ###############################
import pandas as pd
import sqlalchemy as sa
import time
import datetime

import psycopg2

from .config import *

# User = 'awsuser'
# Password = '?,zBRXENgQ}dm5^#'
# Server = 'redshift-tahaz-ds-warehouse-prod.c16ylwk5ty4h.eu-west-1.redshift.amazonaws.com'
# Server = 'jdbc:redshift://redshift-tahaz-ds-warehouse-prod.c16ylwk5ty4h.eu-west-1.redshift.amazonaws.com:5439'


class Logger:

    ############# Initializing #########################
    def __init__(self, projectName, MinSeverityRecorded='medium', printer=False):
        '''    Constractor
            Parameters
                  projectName - the ID for the logger, to be able to retrive it later
                  MinSeverityRecorded - in {'low', 'medium', 'high', 'critical', 'no_log'}, defoult = 'medium'
                     Defines what will actualy be recorded
                       'low' - Will record all logs, Low and above
                       'medium' - Will record logs from medium and above (not 'low')
                       'high' - Will record logs from high and critical
                       'critical' - Will record critical logs only
                       'no_log' - nothing recorded even if the functions are there
                  printer - boolean, Defoult = False
                       True - will also print the meassage if Severity conditions are met
                       False - nothing printed even of logged to DB
            Returns
                  Object
        '''

        # Validations
        if not isinstance(projectName, str):
            raise Exception('Error: projectName must be a string')
            return

        if (len(projectName) < 5) or (len(projectName) > 128):
            raise Exception('Error: projectName must be STR beteen 5 and 128 chars')
            return

        if MinSeverityRecorded not in ['low', 'medium', 'high', 'critical', 'no_log']:
            raise Exception('Error: MinSeverityRecorded not valid')
            return

        if not isinstance(printer, bool):
            raise Exception('Error: printer must be a Boolean')
            return

        self.project = projectName
        self.printer = printer
        self.MinSeverityRecorded = ['low', 'medium', 'high', 'critical', 'no_log'].index(MinSeverityRecorded)

        # Create connection to DB and keep it private
        self.DBconnection = None
        self.DBcursor = None

        if MinSeverityRecorded == 'no_log':
            return

        try:
            self.DBconnection = psycopg2.connect(user=User,
                                                 password=Password,
                                                 host=Server,
                                                 port="5439",
                                                 database="dwh_ds")

            self.DBcursor = self.DBconnection.cursor()

        except (Exception, psycopg2.Error) as error:
            raise ("Logger.init, Failed to crate DB connection", error)

        if printer:
            print('Logger created for ', projectName)

        # Clear logger from expired log records
        # Delete former record if are older than 2 weeks ago
        deleteSQL = """DELETE FROM dwh_ds.private.logger
                WHERE log_at < (CURRENT_DATE - INTERVAL '14 day')"""

        self.DBcursor.execute(deleteSQL)
        self.DBconnection.commit()

    ######### Destructor #####################
    def __del__(self):

        # Close DB connection
        if self.DBconnection:
            self.DBcursor.close()
            self.DBconnection.close()

    ######################################
    def Log(self, msg, severity='medium'):
        ''' Log(msg, severity) - Log the message
            will be logged and printed according to the Project name and MinSeverityRecorded defined in the script

            Parameters
                  msg - the message to log
                  severity - in {'low', 'medium', 'high', 'critical'}
                       The level of this specific call to enable filtering later
            Returns
                  none
        '''
        if not severity in ['low', 'medium', 'high', 'critical']:
            raise Exception('Error: Logger.Log Severity not valid', severity)
            return

        # only record if we at min level or above
        if self.MinSeverityRecorded > (['low', 'medium', 'high', 'critical'].index(severity)):
            return  # do nothing

        if not isinstance(msg, str):
            raise Exception('Error: Logger message must be a string')
            return

            # use the connection and save to log DB
        try:

            postgres_insert_query = """INSERT INTO dwh_ds.private.logger
                ( "project",
                  "severity",
                  "message")
                VALUES (%s,%s,%s)
                """
            record_to_insert = (self.project, severity, msg)
            self.DBcursor.execute(postgres_insert_query, record_to_insert)

            self.DBconnection.commit()
            # print('commit!!!')

        except (Exception, psycopg2.Error) as error:
            print("Failed to insert record to Logger table", error)

        if self.printer:
            print('Logger:', severity, ':', msg)

    ######################################
    def GetLog(self, MinSeverityRetrived='low', Last=100):
        ''' Returns a dataframe with the logs for this project
            Parameters
                  MinSeverityRetrived - in {'low', 'medium', 'high', 'critical'}
                       The Min level of logs to retrive
                  Last = from last call made and up to this number (sorted by time of log)
            Returns
                  pd.dataframe
        '''

        severityList = ['low', 'medium', 'high', 'critical']

        if not MinSeverityRetrived in severityList:
            raise Exception('Error: Logger.Log MinSeverityRetrived not valid', MinSeverityRetrived)
            return

        ret_df = None

        severityListSTR = str(severityList[severityList.index(MinSeverityRetrived):])[1:-1]

        SQL = """SELECT log_at, severity, message FROM dwh_ds.private.logger
            WHERE project = '{projName}'
            AND severity IN ({severityL})
            ORDER BY log_at DESC
            LIMIT {last}""".format(projName=self.project, severityL=severityListSTR, last=Last)

        # create the connection to the database in the postgres server
        engine = sa.create_engine(
            f"postgresql+psycopg2://{User}:{Password}@{Server}:5439/dwh_ds",
            client_encoding='utf8')

        # execute the connection
        conn = engine.connect()

        try:
            ret_df = pd.read_sql_query(sa.text(SQL), conn)

        except Exception as e:
            conn.close()
            raise (e)

        conn.close()

        return ret_df

############################################
# explicit function
def method():
    print("Logger")