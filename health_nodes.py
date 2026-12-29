"""The extra nodes. Their values come from profile.json, so there is one list to keep."""
import json
import os
import time

import udi_interface

HERE = os.path.dirname(os.path.abspath(__file__))
NODES = {'system': ('ehsystem', 'EISY System'),
         'errors': ('eherrors', 'EISY Errors'),
         'insteon': ('ehinsteon', 'EISY Insteon'),
         'inventory': ('ehinventory', 'EISY Inventory')}


def drivers_for(nodedef_id):
    with open(os.path.join(HERE, 'profile.json')) as f:
        profile = json.load(f)
    uom = {e['id']: int(e['ranges'][0]['uom']) for e in profile['editors']}
    node = next(n for n in profile['nodedefs'] if n['id'] == nodedef_id)
    return [{'driver': p['id'], 'value': 0, 'uom': uom[p['editor']], 'name': p['name']} for p in node['properties']]


def get(ctrl, address):
    """The node at this address, added the first time it is needed."""
    made = getattr(ctrl, '_eh_nodes', None)
    if made is None:
        made = ctrl._eh_nodes = {}
    if address not in made:
        nodedef_id, name = NODES[address]
        cls = type('Health_' + address, (udi_interface.Node,),
                   {'id': nodedef_id, 'drivers': drivers_for(nodedef_id), 'commands': {}})
        made[address] = cls(ctrl.poly, ctrl.address, address, name)
        ctrl.poly.addNode(made[address])
        time.sleep(3)
    return made[address]
