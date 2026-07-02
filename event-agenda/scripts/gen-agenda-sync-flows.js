/**
 * Generates StoreConnect record-sync flows for every agenda object that has
 * Custom Data Mappings, mirroring SC_Sponsor_CreateUpdate / SC_Sponsor_Delete.
 *
 * For each object it emits two RecordTriggered autolaunched flows that call the
 * managed invocable `s_c__SyncRecordChangesInvocable`:
 *   - SC_<Base>_CreateUpdate  (RecordAfterSave, CreateAndUpdate, branches Create/Update)
 *   - SC_<Base>_Delete        (RecordBeforeDelete)
 *
 * Run: node scripts/gen-agenda-sync-flows.js
 */
const fs = require('fs');
const path = require('path');

// Objects carrying s_c__Custom_Data_Mapping__c records (see create-agenda-mappings.js)
const OBJECTS = [
  'AgendaEvent__c',
  'AgendaSession__c',
  'AgendaSpeaker__c',
  'AgendaLocation__c',
  'AgendaSessionSpeaker__c',
  'AgendaFavorite__c',
];

const DIR = path.join(__dirname, '..', 'force-app', 'main', 'default', 'flows');
fs.mkdirSync(DIR, { recursive: true });

const syncAction = (obj, actionName, label, operationType, includeOldRef) => `    <actionCalls>
        <name>${actionName}</name>
        <label>${label}</label>
        <locationX>0</locationX>
        <locationY>0</locationY>
        <actionName>s_c__SyncRecordChangesInvocable</actionName>
        <actionType>apex</actionType>
        <dataTypeMappings>
            <typeName>T__newRecord</typeName>
            <typeValue>${obj}</typeValue>
        </dataTypeMappings>
        <dataTypeMappings>
            <typeName>T__oldRecord</typeName>
            <typeValue>${obj}</typeValue>
        </dataTypeMappings>
        <flowTransactionModel>Automatic</flowTransactionModel>
        <inputParameters>
            <name>newRecord</name>
            <value>
                <elementReference>$Record</elementReference>
            </value>
        </inputParameters>
        <inputParameters>
            <name>oldRecord</name>${includeOldRef ? `
            <value>
                <elementReference>$Record__Prior</elementReference>
            </value>` : ''}
        </inputParameters>
        <inputParameters>
            <name>operationType</name>
            <value>
                <stringValue>${operationType}</stringValue>
            </value>
        </inputParameters>
        <nameSegment>s_c__SyncRecordChangesInvocable</nameSegment>
        <offset>0</offset>
        <storeOutputAutomatically>true</storeOutputAutomatically>
    </actionCalls>`;

const META = `    <processMetadataValues>
        <name>BuilderType</name>
        <value>
            <stringValue>LightningFlowBuilder</stringValue>
        </value>
    </processMetadataValues>
    <processMetadataValues>
        <name>CanvasMode</name>
        <value>
            <stringValue>AUTO_LAYOUT_CANVAS</stringValue>
        </value>
    </processMetadataValues>
    <processMetadataValues>
        <name>OriginBuilderType</name>
        <value>
            <stringValue>LightningFlowBuilder</stringValue>
        </value>
    </processMetadataValues>`;

function createUpdateFlow(obj, name) {
  return `<?xml version="1.0" encoding="UTF-8"?>
<Flow xmlns="http://soap.sforce.com/2006/04/metadata">
${syncAction(obj, 'Sync_Update', 'StoreConnect: Sync Record Changes (Update)', 'Update', true)}
${syncAction(obj, 'Sync_Create', 'StoreConnect: Sync Record Changes (Create)', 'Create', true)}
    <apiVersion>66.0</apiVersion>
    <areMetricsLoggedToDataCloud>false</areMetricsLoggedToDataCloud>
    <decisions>
        <name>CHECK_Create</name>
        <label>CHECK_Create</label>
        <locationX>0</locationX>
        <locationY>0</locationY>
        <defaultConnector>
            <targetReference>Sync_Update</targetReference>
        </defaultConnector>
        <defaultConnectorLabel>Create_False</defaultConnectorLabel>
        <rules>
            <name>Create_True</name>
            <conditionLogic>and</conditionLogic>
            <conditions>
                <leftValueReference>$Record__Prior.CreatedDate</leftValueReference>
                <operator>IsNull</operator>
                <rightValue>
                    <booleanValue>true</booleanValue>
                </rightValue>
            </conditions>
            <connector>
                <targetReference>Sync_Create</targetReference>
            </connector>
            <label>Create_True</label>
        </rules>
    </decisions>
    <description>Pushes ${obj} record changes down to StoreConnect.</description>
    <environments>Default</environments>
    <interviewLabel>${name}_CreateUpdate {!$Flow.CurrentDateTime}</interviewLabel>
    <label>${name}_CreateUpdate</label>
${META}
    <processType>AutoLaunchedFlow</processType>
    <start>
        <locationX>0</locationX>
        <locationY>0</locationY>
        <connector>
            <targetReference>CHECK_Create</targetReference>
        </connector>
        <object>${obj}</object>
        <recordTriggerType>CreateAndUpdate</recordTriggerType>
        <triggerType>RecordAfterSave</triggerType>
    </start>
    <status>Active</status>
</Flow>
`;
}

function deleteFlow(obj, name) {
  return `<?xml version="1.0" encoding="UTF-8"?>
<Flow xmlns="http://soap.sforce.com/2006/04/metadata">
${syncAction(obj, 'Sync_Delete', 'StoreConnect: Sync Record Changes (Delete)', 'Delete', false)}
    <apiVersion>66.0</apiVersion>
    <areMetricsLoggedToDataCloud>false</areMetricsLoggedToDataCloud>
    <description>Pushes ${obj} deletions down to StoreConnect.</description>
    <environments>Default</environments>
    <interviewLabel>${name}_Delete {!$Flow.CurrentDateTime}</interviewLabel>
    <label>${name}_Delete</label>
${META}
    <processType>AutoLaunchedFlow</processType>
    <start>
        <locationX>0</locationX>
        <locationY>0</locationY>
        <connector>
            <targetReference>Sync_Delete</targetReference>
        </connector>
        <object>${obj}</object>
        <recordTriggerType>Delete</recordTriggerType>
        <triggerType>RecordBeforeDelete</triggerType>
    </start>
    <status>Active</status>
</Flow>
`;
}

let count = 0;
for (const obj of OBJECTS) {
  const name = 'SC_' + obj.replace(/__c$/, '');
  fs.writeFileSync(path.join(DIR, `${name}_CreateUpdate.flow-meta.xml`), createUpdateFlow(obj, name));
  fs.writeFileSync(path.join(DIR, `${name}_Delete.flow-meta.xml`), deleteFlow(obj, name));
  console.log(`  generated ${name}_CreateUpdate + ${name}_Delete`);
  count += 2;
}
console.log(`\nDone. ${count} flow files written to ${DIR}`);
