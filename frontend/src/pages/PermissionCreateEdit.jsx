import { useState, useEffect } from "react";
import { TextField, Box, Card, CardHeader, CardActions, CardContent
    ,Typography,
    Divider,Button,FormHelperText,  
    Grid, Select, MenuItem, FormControl, InputLabel
 } from "@mui/material";
import { useForm, Controller } from 'react-hook-form';
import { yupResolver } from '@hookform/resolvers/yup';
import * as yup from 'yup';


const schema = yup.object().shape({
  action: yup.string().required('Action is required'),
  page: yup.string().required('PageName is required'),
});


 function PermissionForm({onCancel, onSubmit, defaultData}){
    const {
        handleSubmit,
        control,
        reset,
        formState: { errors }
      } = useForm({
        defaultValues: {
          action: '',
          page: '',
        },
        resolver: yupResolver(schema)
      });

    useEffect(() => {
        if (defaultData) {
          reset(defaultData);
        }
      }, [defaultData, reset]);
    
      const onFormSubmit = (data) => {
        onSubmit({ ...defaultData, ...data });
      };
    
    
    return(
       <Box component="form" onSubmit={handleSubmit(onFormSubmit)} sx={{width:"100%", maxWidth:{xs:"100%", md:"100%", lg:"100%", xl:"100%"} }}>  
            <Card>
                <CardHeader 
                title={defaultData ? 'Update Permission Information ' : 'Create Permissions'} 
                />
                <Divider sx={{mt:2, mb:2}}/>
                <CardContent>
                    <Grid container spacing={2}>
                        <Grid item size={{ xs:12, md:6, xl:6, lg:6}}>
                           <Controller
                                name="action"
                                control={control}
                                render={({ field }) => (
                                    <FormControl fullWidth error={!!errors.action}>
                                    <InputLabel id="action-label">Action</InputLabel>
                                    <Select
                                        labelId="action-label"
                                        label="Action"
                                        {...field}
                                    >
                                        <MenuItem value="view">View</MenuItem>
                                        <MenuItem value="create">Create</MenuItem>
                                        <MenuItem value="edit">Edit</MenuItem>
                                        <MenuItem value="delete">Delete</MenuItem>
                                    </Select>
                                    {errors.action && (
                                        <FormHelperText>{errors.action.message}</FormHelperText>
                                    )}
                                    </FormControl>
                                )}
                                />
                        </Grid>
                         <Grid item size={{ xs:12, md:6, xl:6, lg:6}}>
                            <Controller
                                name="page"
                                control={control}
                                render={({ field }) => (
                                <TextField
                                    {...field}
                                    label="Page Name"
                                    fullWidth
                                    error={!!errors.page}
                                    helperText={errors.page?.message}
                                />
                                )}
                            />
                        </Grid>
                    </Grid>
                </CardContent>
                <CardActions>
                    <Box gap={2} mt={2} sx={{ display: 'flex' }}>
                        <Button type="submit" variant="contained">
                        {defaultData ? 'Update Permission' : 'Create Permission'}
                        </Button>
                        <Button onClick={onCancel} variant="outlined">
                        Cancel
                        </Button>
                    </Box>
                </CardActions>
            </Card>
       </Box>
    )
 }

 export default PermissionForm