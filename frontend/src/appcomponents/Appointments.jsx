import {useEffect,useState} from 'react';
import Box from '@mui/material/Box';
import Grid from '@mui/material/Grid';
import {Button,Container} from '@mui/material'
import Typography from '@mui/material/Typography';
import { dashboardData } from '../api/users/apiUser';
import  StatCard from '../components/StatCard'
import { DataGrid } from '@mui/x-data-grid';
import IconButton from '@mui/material/IconButton';
import EditIcon from '@mui/icons-material/Edit';
import DeleteIcon from '@mui/icons-material/Delete';
import VisibilityIcon from '@mui/icons-material/Visibility';
import { getAppointmentData } from '../api/users/apiUser';
import { useAuth } from '../auth/authContext';
import FullScreenDialog from './AppointmentView'
function AppointmentsToday({booking_type='today'}){
    const [bookingData, setBookingData] = useState({ result: [], total_count: 0 });
    const [loading, setLoading] = useState(false);
    const [page, setPage] = useState(0);
    const [pageSize, setPageSize] = useState(10);
    const { hasPermission } = useAuth();
    const [open, setOpen] = useState(false);
    const [seletedRow, setSeletedRow] = useState(null)
    
      const handleClickOpen = (row) => {
        setSeletedRow(row)
        setOpen(true);
      };
    
      const handleClose = () => {
        setOpen(false);
      };
    
    useEffect(()=>{
        setLoading(true)
        const params = booking_type === 'all' ? { page: page + 1, page_size: pageSize, "booking_type":booking_type} : {"booking_type":booking_type};
        getAppointmentData(params).then(response=>{
            if(response.status === 200){
                setBookingData(response.data.context)
            }
        }).catch(error =>{
            console.log(error)
        }).finally(() => setLoading(false))

    },[booking_type, page, pageSize])
    return(
        <Box width={"100%"}>
            <Typography component="h2" variant="h6">{booking_type === 'all' ? 'All Appointments' : "Today's Appointments"}</Typography>
            <DataGrid 
            rows={bookingData.result || []}
            rowCount={bookingData.total_count || 0}
            pageSizeOptions={[10, 25, 50, 100,150,200,250]}
            paginationMode={booking_type === 'all'? "server":"client"}
            paginationModel={{ page, pageSize }}
            page={page}
            loading={loading}
            onPaginationModelChange={(model) => {
                setPage(model.page);
                setPageSize(model.pageSize);
            }}
            getRowId={(row) => row.id}
            columns={[{ field: 'patient_code', headerName: 'Patient Code', flex: 1 },
                    { field: 'patient_name', headerName:'Patient Name', flex: 2 },
                    { field: 'reason', headerName: 'Reason/Cause', flex: 3 },
                    { field: 'scheduled_at', headerName: 'Scheduled', flex: 3 },
                    { field: 'status', headerName: 'Status', flex: 1 },
                    {
                        field: 'actions',
                        headerName: 'Actions',
                        flex: 3,
                        sortable: false,
                        renderCell: (params) => (
                        <>
                            {hasPermission('appointment', 'view') && (
                            <IconButton onClick={() => handleClickOpen(params.row)} sx={{ mr: 1 }}>
                                <VisibilityIcon color="primary" />
                                
                            </IconButton>
                            )}
                            {hasPermission('appointment', 'view') && (booking_type==='today') && (
                            <IconButton onClick={() => handleEdit(params.row)} sx={{ mr: 1 }}>
                                <EditIcon color="primary" />
                            </IconButton>
                            )}
                            
                            {hasPermission('appointment', 'view') && (
                            <IconButton onClick={() => handleDeleteConfirmation(params.row)} sx={{ mr: 1 }}>
                                <DeleteIcon color="error" />
                            </IconButton>
                            )}
                        </>
                        )
                    }
                ]}

            />
            <FullScreenDialog  row={seletedRow} open={open} handleClickOpen={handleClickOpen}
                handleClose={handleClose}/>
        </Box>
        
    );
}

export default AppointmentsToday;