from escalation import check

assert check("पूरे खेत में पत्ते पीले हो गए हैं") == ["whole_plot_yellowing"]
assert check("haan, poore khet mein", "पत्ते पीले") == ["whole_plot_yellowing"]
assert check("The plants wilted suddenly") == ["sudden_wilting"]
assert check("कीड़ों का झुंड आया है") == ["pest_swarm"]
assert check("पांच एकड़ में पत्ते पीले हो रहे हैं") == []
assert check("पूरे खेत में नहीं", "पत्ते पीले") == []
assert check("there is no swarm") == []
print("All escalation tests passed")
