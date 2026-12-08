#!/usr/bin/env python
import os
import json
import time
import pika
import uproot
import vector
import awkward as ak

params = pika.ConnectionParameters(os.getenv('RABBITMQ_HOST', 'localhost'), heartbeat=0, connection_attempts=10, retry_delay=3) # retry while RabbitMQ is starting
fraction = 1 # reduce this is if you want the code to run quicker

# Notebook imports 
def cut_lep_type(lep_type):
    sum_lep_type = lep_type[:, 0] + lep_type[:, 1] + lep_type[:, 2] + lep_type[:, 3]
    lep_type_cut_bool = (sum_lep_type != 44) & (sum_lep_type != 48) & (sum_lep_type != 52)
    return lep_type_cut_bool # True means we should remove this entry (lepton type does not match)

# Cut lepton charge
def cut_lep_charge(lep_charge):
    # first lepton in each event is [:, 0], 2nd lepton is [:, 1] etc
    sum_lep_charge = lep_charge[:, 0] + lep_charge[:, 1] + lep_charge[:, 2] + lep_charge[:, 3] != 0
    return sum_lep_charge # True means we should remove this entry (sum of lepton charges is not equal to 0)

# Calculate invariant mass of the 4-lepton state
# [:, i] selects the i-th lepton in each event
def calc_mass(lep_pt, lep_eta, lep_phi, lep_e):
    p4 = vector.zip({"pt": lep_pt, "eta": lep_eta, "phi": lep_phi, "E": lep_e})
    invariant_mass = (p4[:, 0] + p4[:, 1] + p4[:, 2] + p4[:, 3]).M # .M calculates the invariant mass
    return invariant_mass

def cut_trig_match(lep_trigmatch):
    trigmatch = lep_trigmatch
    cut1 = ak.sum(trigmatch, axis=1) >= 1
    return cut1

def cut_trig(trigE,trigM):
    return trigE | trigM

def calc_weight(weight_variables, events, lumi):
    total_weight = lumi * 1000 / events["sum_of_weights"]
    for variable in weight_variables:
        total_weight = total_weight * abs(events[variable])
    return total_weight

def ID_iso_cut(IDel,IDmu,isoel,isomu,pid):
    thispid = pid
    return (ak.sum(((thispid == 13) & IDmu & isomu) | ((thispid == 11) & IDel & isoel), axis=1) == 4)

def process_data(sample, url):
    """Montecarlo and data import"""
    # Define empty list to hold all data for this sample
    tree = uproot.open(url + ":analysis")
    weight_variables, variables = ["filteff","kfac","xsec","mcWeight","ScaleFactor_PILEUP", "ScaleFactor_ELE", "ScaleFactor_MUON", "ScaleFactor_LepTRIGGER"], ['lep_pt','lep_eta','lep_phi','lep_e','lep_charge','lep_type','trigE','trigM','lep_isTrigMatched','lep_isLooseID','lep_isMediumID','lep_isLooseIso','lep_type']
    sample_data = []

    is_mc = (sample != "Data")  # Flag to process montecarlo
    if is_mc == 1:
        variables = variables + weight_variables + ["sum_of_weights"]

    for data in tree.iterate(variables, library="ak", entry_stop=tree.num_entries*fraction): # process up to numevents*fraction
        # We can use data[~boolean] to remove entries from the data set
        data = data[cut_trig(data.trigE, data.trigM)]
        data = data[cut_trig_match(data.lep_isTrigMatched)]

        # Record transverse momenta (see bonus activity for explanation)
        data['leading_lep_pt'] = data['lep_pt'][:,0]
        data['sub_leading_lep_pt'] = data['lep_pt'][:,1]
        data['third_leading_lep_pt'] = data['lep_pt'][:,2]
        data['last_lep_pt'] = data['lep_pt'][:,3]

        # Cuts on transverse momentum
        data = data[data['leading_lep_pt'] > 20]
        data = data[data['sub_leading_lep_pt'] > 15]
        data = data[data['third_leading_lep_pt'] > 10]

        data = data[ID_iso_cut(data.lep_isLooseID,
                            data.lep_isMediumID,
                            data.lep_isLooseIso,
                            data.lep_isLooseIso,
                            data.lep_type)]

        # Lepton cuts

        lep_type = data['lep_type']
        data = data[~cut_lep_type(lep_type)]
        lep_charge = data['lep_charge']
        data = data[~cut_lep_charge(lep_charge)]

        data['mass'] = calc_mass(data['lep_pt'], data['lep_eta'], data['lep_phi'], data['lep_e'])

        # Monte Carlo steps
        if is_mc == 1:
            data['totalWeight'] = calc_weight(weight_variables, data, lumi = 36.6)
        
        # Append data to the whole sample data list
        sample_data.append(data)

    # turns sample_data back into an awkward array
    data_A = ak.concatenate(sample_data)
    return(data_A)

def send_result(channel, result):
    channel.basic_publish(
        exchange='',
        routing_key='results',
        body=json.dumps(result),
        properties=pika.BasicProperties(delivery_mode=pika.DeliveryMode.Persistent),
    )

def callback(channel, method, properties, body):
    """call back runs the program"""
    t_start = time.time()
    sample, url = json.loads(body) # queue_gen sends (sample_name, url)
    print(f"Processing {sample}: {url}", flush=True)

    ### MAIN FUNCTION
    processed = process_data(sample, url)

    # Only send what the histogram needs, as plain lists so JSON can encode them
    result = {"sample": sample,"url": url, "mass": ak.to_list(processed["mass"])}
    if sample != "Data":
        result["weight"] = ak.to_list(processed["totalWeight"])

    send_result(channel, result)
    print("RUNINFO " + json.dumps({"stage": "processed", "url": url, "sample": sample, "n_events": len(result["mass"]),
                                   "t_start": t_start, "t_end": time.time()}), flush=True) # times are time.time() Unix seconds
    channel.basic_ack(delivery_tag=method.delivery_tag)  # ack only after the result is sent
    print(f"Done {url}: {len(result['mass'])} events", flush=True)

connection = pika.BlockingConnection(params)
channel = connection.channel()
channel.queue_declare(queue='datafiles', durable=True)
channel.queue_declare(queue='results', durable=True)
channel.basic_qos(prefetch_count=1)
channel.basic_consume(queue='datafiles', on_message_callback=callback)
channel.start_consuming()