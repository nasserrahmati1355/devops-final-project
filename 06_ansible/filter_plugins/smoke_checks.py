"""Validate temporary probe ownership, placement and endpoints before testing."""
import ipaddress

OWNER='rahmati-devops-smoke'
NAMESPACE='devops-smoke'
PODS={'smoke-master':'rahmatik8smaster01','smoke-worker':'rahmatik8sworker01'}


def owned_objects(document):
    rows=document.get('items')
    if not isinstance(rows,list): raise ValueError('Unexpected object list')
    for row in rows:
        meta=row.get('metadata',{})
        if (row.get('kind') not in ('Pod','Service') or meta.get('name') not in PODS
                or meta.get('namespace')!=NAMESPACE or meta.get('labels',{}).get('app.kubernetes.io/managed-by')!=OWNER):
            raise ValueError('Existing probe name belongs to another object; no overwrite/delete permitted')
    return True


def cluster_nodes(document,expected):
    rows=document.get('items',[])
    if len(rows)!=len(expected) or {r['metadata']['name'] for r in rows}!=set(expected):
        raise ValueError('Unexpected registered cluster nodes')
    result=[]
    for row in rows:
        name=row['metadata']['name'];status=row['status']
        addresses=[a['address'] for a in status.get('addresses',[]) if a['type']=='InternalIP']
        ready=any(c['type']=='Ready' and c['status']=='True' for c in status.get('conditions',[]))
        if addresses!=[expected[name]] or not ready or status['nodeInfo']['kubeletVersion']!='v1.37.4':
            raise ValueError('Node readiness, private identity or Kubernetes version differs')
        result.append(dict(name=name,private_ip=addresses[0],ready=True,version='v1.37.4'))
    return result


def pod_endpoints(document):
    owned_objects(document)
    rows=document.get('items',[])
    if len(rows)!=2 or any(r.get('kind')!='Pod' for r in rows) or {r['metadata']['name'] for r in rows}!=set(PODS):
        raise ValueError('Expected the two exact network-probe pods')
    result={}
    for row in rows:
        name=row['metadata']['name'];spec=row['spec'];status=row['status']
        address=ipaddress.ip_address(status.get('podIP',''))
        if (spec.get('nodeName')!=PODS[name] or spec.get('hostNetwork',False)
                or address.version!=4 or address not in ipaddress.ip_network('10.244.0.0/16')
                or not any(c['type']=='Ready' and c['status']=='True' for c in status.get('conditions',[]))):
            raise ValueError('Probe must be Ready on its expected node with a real overlay PodIP')
        result[name]=str(address)
    if len(set(result.values()))!=2: raise ValueError('Probe pod addresses must differ')
    return result


def http_cases(document):
    endpoints=pod_endpoints(document);result=[]
    for source,target in [('smoke-master','smoke-worker'),('smoke-worker','smoke-master')]:
        for route,host in [('pod-to-pod',endpoints[target]),('service-DNS',target+'.'+NAMESPACE+'.svc.cluster.local')]:
            result.append(dict(source=source,target=target,route=route,
                               url='http://'+host+':8080/index.html',expected='rahmati-'+target))
    return result


class FilterModule:
    def filters(self):
        return dict(smoke_owned_objects=owned_objects,smoke_cluster_nodes=cluster_nodes,
                    smoke_pod_endpoints=pod_endpoints,smoke_http_cases=http_cases)
