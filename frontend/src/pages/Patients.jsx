import axios from 'axios'
import {useState,useEffect} from 'react'
import Typography from '@mui/material/Typography';
import {createPatient, getPatientDetails,editPatient,deletePatient} from '../api/users/apiUser' 
import { DataGrid } from "@mui/x-data-grid";
import Chip from '@mui/material/Chip'
import { Box,Button,Dialog,
  DialogTitle,
  DialogContent,
  DialogActions } from '@mui/material';
import IconButton from '@mui/material/IconButton';
import EditIcon from '@mui/icons-material/Edit';
import DeleteIcon from '@mui/icons-material/Delete';
import { useAuth } from '../auth/authContext';
import AddIcon from '@mui/icons-material/Add'
import PatientForm from './PatientCreateUpdate'
import {ToastAlert} from '../components/ToastAlert'; 


const colorMap = {
    'A+': 'error',
    'A-': 'warning',
    'B+': 'info',
    'B-': 'primary',
    'AB+': 'secondary',
    'AB-': 'default',
    'O-': 'error',
    'O+': 'success',
   };

function PatientDetails(){
    const { hasPermission } = useAuth();
    const [userdata, setUserData] = useState([])
    const [columns, setColumns] = useState([])
    const [rows, setRows] = useState([])
    const [page, setPage] = useState(0);
    const [pageSize, setPageSize] = useState(10);
    const [loading, setLoading] = useState(false);
    const [error,setErrorMessage] = useState('')
    const [success, setSuccessMessage] = useState(null);
    const [formMode, setFormMode] = useState(null); // 'create' | 'edit'
    const [editingPatient, seteditingPatientDetails] = useState(null);
    const [rowcount,setRowCount] = useState(0)
    const [deleteRow, setDeleteRow] = useState(null);
    const [openDialog, setOpenDialog] = useState(false);

    const handleEdit = (row) => {
        seteditingPatientDetails(row);
        setFormMode('edit');
    };
    const fetchData = async () =>{
        setLoading(true)
        const response = await getPatientDetails({ page: page+1, per_page: pageSize});
        //     setColumns(dynamicColumns);
            setRows(response.data.result);
            setRowCount(response.data.total_count)
        // }

        if (response.data.result){
            setUserData(response.data.result)
        }else{
            setError(response.data.error)
        }
        setLoading(false)
    };
    
    useEffect(() => {
        fetchData(page,pageSize);
    }, [page,pageSize]);

    const handleFormSubmit = async (data) => {
        if (formMode === 'edit') {
           await editPatient(editingPatient.id,data).then(response =>{
            setSuccessMessage(response.data.success)
            setErrorMessage(null)
            setFormMode(null);
            seteditingPatientDetails(null);
            fetchData(); // refresh
           }).catch(error =>{
            setErrorMessage(error.response.data.error || 'Failed to update  patient');
                setSuccessMessage(null);
           })
        } else {
          
           await createPatient(data).then(response =>{
            if(response.status === 201){
                setSuccessMessage('Patient Created Successfully');
                setErrorMessage(null);
                setFormMode(null);
                seteditingPatientDetails(null);
            }else{
                setErrorMessage(response.data.error);
                setSuccessMessage(null);
                seteditingPatientDetails(null);

            }
            fetchData(); // refresh table
          }).catch(error =>{
                console.log(error)
                setErrorMessage(error.response.data.error || 'Failed to create patient');
                setSuccessMessage(null);
          })
          
        }
        
      };
     const handleDeleteConfirmation = (row) => {
        setDeleteRow(row);
        setOpenDialog(true);
      };
      const handleDelete = async () => {
        await deletePatient(deleteRow.id).then(response =>{
            setSuccessMessage('Patient deleted successfully');
            fetchData(); // refresh table
        }).catch (error => {
            setErrorMessage(error.response?.data?.error || 'Failed to delete role');
          })
          setOpenDialog(false);
        }
    return (
        <Box sx={{ width: '100%', maxWidth: { sm: '100%', md: '1700px' } }}>
            <Dialog open={openDialog} onClose={() => setOpenDialog(false)}>
                <DialogTitle>Confirm Deletion</DialogTitle>
                <DialogContent>
                <Typography>Are you sure you want to delete this item?</Typography>
                </DialogContent>
                <DialogActions>
                <Button onClick={() => setOpenDialog(false)}>Cancel</Button>
                <Button onClick={handleDelete} color="error" variant="contained">
                    Delete
                </Button>
                </DialogActions>
            </Dialog>

            {formMode === null && hasPermission('patient', 'create') && (
          <Box sx={{ mb: 2, display: 'flex', justifyContent: 'flex-end' }}>
            <Button
            startIcon={<AddIcon />}
            variant="contained"
            color="primary"
            onClick={() => setFormMode('create')}
          >
            Add New Patient
          </Button>
          </Box>
            )}
         {formMode ? (
        <PatientForm
          onCancel={() => {
            setFormMode(null);
            seteditingPatientDetails(null);
          }}
          onSubmit={handleFormSubmit}
          defaultData={formMode === 'edit' ? editingPatient : null}
        />
      ) : (
       <Box sx={{ width: '100%', overflowX: 'auto', height: 'calc(115vh - 200px)' }}>
        <DataGrid
            rows={rows}
            columns={[{ field: 'patient_code', headerName: 'Patient ID', flex: 2 },
                { field: 'name', headerName:'Name', flex: 2 },
                { field: 'phone', headerName: 'Mobile Number', flex: 2 },
                { field: 'emergency_contact', headerName: 'Emergency Contact', flex: 1 },
                { field: 'address', headerName: 'Address', flex: 2 },
                { field: 'gender', headerName: 'Gender', flex: 2 },
                { field: 'blood_group', headerName: 'Blood Group', flex: 1 },
                {
                    field: 'actions',
                    headerName: 'Actions',
                    flex: 3,
                    sortable: false,
                    renderCell: (params) => (
                    <>
                        {!hasPermission('patient', 'edit') && (
                        <IconButton onClick={() => handleEdit(params.row)} sx={{ mr: 1 }}>
                            <EditIcon color="primary" />
                        </IconButton>
                        )}
                        {!hasPermission('patient', 'delete') && (
                        <IconButton onClick={() => handleDeleteConfirmation(params.row)}>
                            <DeleteIcon color="error" />
                        </IconButton>
                        )}
                    </>
                    )
                }
            ]}
            getRowId={(row) => row.id}
            loading={loading}
            pageSizeOptions={[10, 25, 50, 100,150,200,250]}
            paginationModel={{ page, pageSize }}
            pagination
            rowCount={rowcount}
            paginationMode="server"
            onPaginationModelChange={(model) => {
                setPage(model.page);
                setPageSize(model.pageSize);
            }}
            columnVisibilityModel={{
                id: false, 
            }}/>
            
            </Box>
      )}
      {error && (
                  <ToastAlert
                    msg={ typeof error === 'string' ? error: 'Something went wrong' }
                    p_open={true}
                    p_vertical="top"
                    p_horizontal="right"
                    hideduration={6000}
                    p_severity={'error'}
                  />
                )}
                {success && (
                  <ToastAlert
                    msg={ typeof success === 'string' ? success: 'Something went wrong' }
                    p_open={true}
                    p_vertical="top"
                    p_horizontal="right"
                    hideduration={6000}
                    p_severity={'success'}
                  />
                )}
         </Box>
    )
} 

export default PatientDetails;