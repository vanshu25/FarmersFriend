### Knowledge base
| Chunks in collection | Unique chunk texts | Unique sources | Topics |
|---|---|---|---|
| 32 | 8 | 1 | bloat, coccidiosis, footrot, lameness, mastitis, newcastle, ped, respiratory |

### Retrieval (n = 6 in-KB cases; deduplicated chunks)
| System | Recall@1 | Recall@4 | MRR |
|---|---|---|---|
| dense | 0.833 | 1.000 | 0.917 |
| bm25 | 0.833 | 1.000 | 0.917 |

### By gold_topic
| gold_topic | n | Dense R@1 | Dense R@4 | Dense MRR | BM25 R@1 | BM25 R@4 | BM25 MRR |
|---|---|---|---|---|---|---|---|
| bloat | 1 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| coccidiosis | 1 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| lameness | 1 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| mastitis | 1 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| newcastle | 1 | 0.000 | 1.000 | 0.500 | 1.000 | 1.000 | 1.000 |
| respiratory | 1 | 1.000 | 1.000 | 1.000 | 0.000 | 1.000 | 0.500 |

### Dense distance distribution (squared L2 on normalised embeddings; lower = closer)
| Group | n | min | p25 | median | p75 | max |
|---|---|---|---|---|---|---|
| relevant_chunk | 6 | 0.512 | 0.636 | 0.769 | 0.863 | 0.901 |
| irrelevant_chunk | 42 | 0.744 | 1.113 | 1.265 | 1.364 | 1.682 |
| out_of_kb_query_top1 | 4 | 0.861 | 0.876 | 0.926 | 0.967 | 0.979 |

Relevant chunks fully separable from irrelevant/out-of-KB by a single threshold: **False**

### Threshold sweep (fraction of chunks with distance < threshold)
| Threshold | Relevant kept | Irrelevant kept | Out-of-KB top-1 kept |
|---|---|---|---|
| 0.8 | 0.667 | 0.024 | 0.000 |
| 1.0 | 1.000 | 0.143 | 1.000 |
| 1.1 | 1.000 | 0.190 | 1.000 |
| 1.2 | 1.000 | 0.405 | 1.000 |
| 1.3 | 1.000 | 0.571 | 1.000 |
| 1.5 | 1.000 | 0.929 | 1.000 |

### Per case (dense vs BM25 top-4 topics)
| case | gold_topic | Dense top-4 (topic, dist) | BM25 top-4 (topic, score) | Distinct texts in deployed top-4 |
|---|---|---|---|---|
| C01 | respiratory | respiratory 0.851; mastitis 0.986; lameness 1.121; bloat 1.137 | mastitis 2.20; respiratory 0.97; bloat 0.95; lameness 0.00 | 1 |
| C02 | mastitis | mastitis 0.512; respiratory 1.040; bloat 1.068; lameness 1.112 | mastitis 15.53; respiratory 1.64; lameness 0.00; newcastle 0.00 | 1 |
| C03 | lameness | lameness 0.678; footrot 0.963; mastitis 0.996; respiratory 1.135 | lameness 9.34; mastitis 4.40; footrot 3.44; bloat 1.59 | 1 |
| C04 | bloat | bloat 0.901; mastitis 0.958; lameness 1.110; respiratory 1.131 | bloat 8.91; mastitis 5.22; respiratory 0.97; lameness 0.00 | 1 |
| C05 | none | mastitis 0.861; respiratory 1.098; lameness 1.131; bloat 1.259 | mastitis 5.91; bloat 3.19; respiratory 0.00; lameness 0.00 | 1 |
| C06 | none | mastitis 0.979; bloat 0.979; respiratory 0.995; lameness 1.132 | mastitis 8.11; lameness 0.96; footrot 0.93; respiratory 0.00 | 1 |
| K01 | coccidiosis | coccidiosis 0.771; newcastle 0.919; bloat 1.206; ped 1.274 | coccidiosis 8.53; ped 0.93; respiratory 0.00; mastitis 0.00 | 1 |
| K02 | newcastle | coccidiosis 0.744; newcastle 0.767; ped 1.113; bloat 1.162 | newcastle 5.52; coccidiosis 2.88; ped 0.64; respiratory 0.00 | 1 |
| K03 | none | newcastle 0.931; coccidiosis 1.002; footrot 1.297; bloat 1.301 | mastitis 1.51; respiratory 0.00; lameness 0.00; newcastle 0.00 | 1 |
| K04 | none | coccidiosis 0.920; newcastle 1.024; bloat 1.274; lameness 1.363 | coccidiosis 1.71; respiratory 1.64; mastitis 0.00; lameness 0.00 | 1 |
