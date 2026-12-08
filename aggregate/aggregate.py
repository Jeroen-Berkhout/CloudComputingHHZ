#!/usr/bin/env python
# Aggregate the data to form a histogram
import os
import json
import time
import pika
import numpy as np # for numerical calculations such as histogramming
import matplotlib
matplotlib.use("Agg") # no display inside a container
import matplotlib.pyplot as plt # for plotting
from matplotlib.ticker import AutoMinorLocator # for minor ticks
import awkward as ak # to represent nested data in columnar format

# Plotting code is from the notebook, but the workers now do the cuts and send masses/weights
# over RabbitMQ, so collect_results replaces the file loop. Results are plain dicts so .totalWeight is now 
# ['totalWeight'], functions take arguments instead of globals,
# and the plot is saved to a png as there's no screen in the container. No significance calc.

MeV = 0.001
GeV = 1.0

lumi = 36.6 # fb-1 # data size of the full release
fraction = 1 # reduce this is if you want the code to run quicker

output_dir = os.getenv("OUTPUT_DIR", ".")

# Sample names and colours, must match the keys in queue_gen.py exactly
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

# x-axis range of the plot
xmin = 80 * GeV
xmax = 250 * GeV

# Histogram bin setup
step_size = 2.5 * GeV
bin_edges = np.arange(start=xmin, # The interval includes this value
                    stop=xmax+step_size, # The interval doesn't include this value
                    step=step_size ) # Spacing between values
bin_centres = np.arange(start=xmin+step_size/2, # The interval includes this value
                        stop=xmax+step_size/2, # The interval doesn't include this value
                        step=step_size ) # Spacing between values


def get_expected_count(channel):
    for method, properties, body in channel.consume('job_info'):
        channel.basic_ack(method.delivery_tag)
        channel.cancel()
        return json.loads(body)["n_files"]


def collect_results(channel, n_expected):
    """Read results until every file has reported back. Returns all_data[sample]['mass' / 'totalWeight']."""
    masses = {}
    weights = {}
    seen = set()

    for method, properties, body in channel.consume('results'):
        result = json.loads(body)
        url, sample = result["url"], result["sample"]

        if url not in seen: # ignore duplicates from redelivered messages
            seen.add(url)
            print("RUNINFO " + json.dumps({"stage": "received", "url": url, "t": time.time()}), flush=True) # times are time.time() Unix seconds
            masses.setdefault(sample, []).append(np.array(result["mass"]))
            if "weight" in result:
                weights.setdefault(sample, []).append(np.array(result["weight"]))
            print(f"[{len(seen)}/{n_expected}] {sample}: {len(result['mass'])} events", flush=True)

        channel.basic_ack(method.delivery_tag)
        if len(seen) == n_expected:
            break

    channel.cancel()

    # Same layout as all_data in the notebook: all_data[sample]['mass'], all_data[sample]['totalWeight']
    all_data = {}
    for sample in masses:
        all_data[sample] = {'mass': np.concatenate(masses[sample])}
        if sample in weights:
            all_data[sample]['totalWeight'] = np.concatenate(weights[sample])
    return all_data


def histogram_inputs(all_data, samples):
    data_x,_ = np.histogram(ak.to_numpy(all_data['Data']['mass']),
                            bins=bin_edges ) # histogram the data
    data_x_errors = np.sqrt( data_x ) # statistical error on the data

    signal_x = ak.to_numpy(all_data[r'Signal ($m_H$ = 125 GeV)']['mass']) # histogram the signal
    signal_weights = ak.to_numpy(all_data[r'Signal ($m_H$ = 125 GeV)']['totalWeight']) # get the weights of the signal events
    signal_color = samples[r'Signal ($m_H$ = 125 GeV)']['color'] # get the colour for the signal bar

    mc_x = [] # define list to hold the Monte Carlo histogram entries
    mc_weights = [] # define list to hold the Monte Carlo weights
    mc_colors = [] # define list to hold the colors of the Monte Carlo bars
    mc_labels = [] # define list to hold the legend labels of the Monte Carlo bars

    for sample in samples: # loop over samples
        if sample not in ['Data', r'Signal ($m_H$ = 125 GeV)']: # if not data nor signal
            mc_x.append( ak.to_numpy(all_data[sample]['mass']) ) # append to the list of Monte Carlo histogram entries
            mc_weights.append( ak.to_numpy(all_data[sample]['totalWeight']) ) # append to the list of Monte Carlo weights
            mc_colors.append( samples[sample]['color'] ) # append to the list of Monte Carlo bar colors
            mc_labels.append( sample ) # append to the list of Monte Carlo legend labels
    return(data_x,data_x_errors,signal_x,signal_weights,signal_color,mc_x,mc_weights,mc_colors,mc_labels)


def main_plot_final(data_x,data_x_errors,signal_x,signal_weights,signal_color,mc_x,mc_weights,mc_colors,mc_labels):
    # *************
    # Main plot
    # *************
    fig, main_axes = plt.subplots(figsize=(12, 8))

    # plot the data points
    main_axes.errorbar(x=bin_centres, y=data_x, yerr=data_x_errors,
                        fmt='ko', # 'k' means black and 'o' is for circles
                        label='Data')

    # plot the Monte Carlo bars
    mc_heights = main_axes.hist(mc_x, bins=bin_edges,
                                weights=mc_weights, stacked=True,
                                color=mc_colors, label=mc_labels )

    mc_x_tot = mc_heights[0][-1] # stacked background MC y-axis value

    # calculate MC statistical uncertainty: sqrt(sum w^2)
    mc_x_err = np.sqrt(np.histogram(np.hstack(mc_x), bins=bin_edges, weights=np.hstack(mc_weights)**2)[0])

    # plot the signal bar
    signal_heights = main_axes.hist(signal_x, bins=bin_edges, bottom=mc_x_tot,
                    weights=signal_weights, color=signal_color,
                    label=r'Signal ($m_H$ = 125 GeV)')

    # plot the statistical uncertainty
    main_axes.bar(bin_centres, # x
                    2*mc_x_err, # heights
                    alpha=0.5, # half transparency
                    bottom=mc_x_tot-mc_x_err, color='none',
                    hatch="////", width=step_size, label='Stat. Unc.' )

    # set the x-limit of the main axes
    main_axes.set_xlim( left=xmin, right=xmax )

    # separation of x axis minor ticks
    main_axes.xaxis.set_minor_locator( AutoMinorLocator() )

    # set the axis tick parameters for the main axes
    main_axes.tick_params(which='both', # ticks on both x and y axes
                            direction='in', # Put ticks inside and outside the axes
                            top=True, # draw ticks on the top axis
                            right=True ) # draw ticks on right axis

    # x-axis label
    main_axes.set_xlabel(r'4-lepton invariant mass $\mathrm{m_{4l}}$ [GeV]',
                        fontsize=13, x=1, horizontalalignment='right' )

    # write y-axis label for main axes
    main_axes.set_ylabel('Events / '+str(step_size)+' GeV',
                            y=1, horizontalalignment='right')

    # set y-axis limits for main axes
    main_axes.set_ylim( bottom=0, top=np.amax(data_x)*2.0 )

    # add minor ticks on y-axis for main axes
    main_axes.yaxis.set_minor_locator( AutoMinorLocator() )

    # Add text 'ATLAS Open Data' on plot
    plt.text(0.1, # x
                0.93, # y
                'ATLAS Open Data', # text
                transform=main_axes.transAxes, # coordinate system used is that of main_axes
                fontsize=16 )

    # Add text 'for education' on plot
    plt.text(0.1, # x
                0.88, # y
                'for education', # text
                transform=main_axes.transAxes, # coordinate system used is that of main_axes
                style='italic',
                fontsize=12 )

    # Add energy and luminosity
    lumi_used = str(lumi*fraction) # luminosity to write on the plot
    plt.text(0.1, # x
                0.82, # y
                r'$\sqrt{s}$=13 TeV,$\int$L dt = '+lumi_used+' fb$^{-1}$', # text
                transform=main_axes.transAxes,fontsize=16 ) # coordinate system used is that of main_axes

    # Add a label for the analysis carried out
    plt.text(0.1, # x
                0.76, # y
                r'$H \rightarrow ZZ^* \rightarrow 4\ell$', # text
                transform=main_axes.transAxes,fontsize=16 ) # coordinate system used is that of main_axes

    # draw the legend
    my_legend = main_axes.legend( frameon=False, fontsize=16 ) # no box around the legend

    # save the plot (no screen inside a container)
    path = os.path.join(output_dir, "HZZ_mass.png")
    fig.savefig(path)
    print(f"Saved plot to {path}", flush=True)


if __name__ == "__main__":
    params = pika.ConnectionParameters(os.getenv('RABBITMQ_HOST', 'localhost'), heartbeat=0, connection_attempts=10, retry_delay=3)
    connection = pika.BlockingConnection(params)
    channel = connection.channel()
    channel.queue_declare(queue='job_info', durable=True)
    channel.queue_declare(queue='results', durable=True)

    n_expected = get_expected_count(channel)
    print(f"Waiting for {n_expected} results", flush=True)

    all_data = collect_results(channel, n_expected)
    connection.close()

    main_plot_final(*histogram_inputs(all_data, defs))
