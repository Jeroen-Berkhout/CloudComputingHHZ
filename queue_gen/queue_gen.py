#!/usr/bin/env python
import pika
import uproot # for reading .root files
import json
import atlasopenmagic as atom
import os
import time



def list_files():
    samples = atom.build_dataset(defs, skim=skim, protocol='https', cache=True)
    # data15_periodD = samples['Data']['list'][0]
    # tree = uproot.open(data15_periodD + ":analysis")
    files = []
    for sample_name in samples:
        file_urls = samples[sample_name]['list']
        for url in file_urls:
            files.append((sample_name, url))
    return files


def count_events(url):
    """Number of events in a file's 'analysis' tree (reads only the file header).
    'simplecache::' is removed so the count doesn't download the whole file."""
    with uproot.open(url.removeprefix("simplecache::")) as root_file:
        return root_file["analysis"].num_entries


def sort_largest_first(files):
    """Order the (sample, url) list by number of events, biggest first.

    RabbitMQ hands out tasks in publish order, so the slowest files start straight
    away and the small ones fill the gaps at the end of the run.
    """
    events_per_url = {url: count_events(url) for sample, url in files}
    return sorted(files, key=lambda file: events_per_url[file[1]], reverse=True)


if __name__ == "__main__":
    ## Declarations
    atom.set_release('2025e-13tev-beta')
    defs = {
        r'Data':{'dids':['data']},
        r'Background $Z,t\bar{t},t\bar{t}+V,VVV$':{'dids': [410470,410155,410218,
                                                            410219,412043,364243,
                                                            364242,364246,364248,
                                                            700320,700321,700322,
                                                            700323,700324,700325], 'color': "#6b59d3" }, # purple
        r'Background $ZZ^{*}$':     {'dids': [700600],'color': "#ff0000" },# red
        r'Signal ($m_H$ = 125 GeV)':  {'dids': [345060, 346228, 346310, 346311, 346312,
                                            346340, 346341, 346342],'color': "#00cdff" },# light blue
    }

    lumi = 36.6 # fb-1 # data size of the full release
    fraction = 1.0 # reduce this is if you want the code to run quicker
    skim = "exactly4lep"


    # Use the os to avoid hard coded hostnames // Swap to local if no host found. 
    params = pika.ConnectionParameters(os.getenv('RABBITMQ_HOST', 'localhost'), heartbeat=0, connection_attempts=10, retry_delay=3)
    # create the connection to broker
    connection = pika.BlockingConnection(params)
    channel = connection.channel()

    # create the queue, if it doesn't already exist
    channel.queue_declare(queue='datafiles', durable = True)
    channel.queue_declare(queue='job_info', durable = True)

    files = list_files()
    files = sort_largest_first(files)
    # send a simple message
    for file in files:
        channel.basic_publish(exchange='',routing_key='datafiles',body=json.dumps(file))
        print("RUNINFO " + json.dumps({"stage": "sent", "url": file[1], "t": time.time()}), flush=True) # times are time.time() Unix seconds

    # tell the aggregator how many results to wait for
    channel.basic_publish(exchange='',routing_key='job_info',body=json.dumps({"n_files": len(files)}))

    # log message sending and exit
    print(f"Sent {len(files)} messages")
    connection.close()

